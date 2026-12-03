from __future__ import annotations

from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.common.exceptions import AppError
from apps.common.i18n import get_request_language, localized
from apps.common.throttles import AIThrottle

from .models import Course, Lesson, LessonProgress

TAG = ["Academy"]
PASS_SCORE = 50


class CourseSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    slug = serializers.CharField()
    title = serializers.CharField()
    description = serializers.CharField()
    level = serializers.CharField()
    icon = serializers.CharField()
    color = serializers.CharField()
    lessons_total = serializers.IntegerField()
    lessons_completed = serializers.IntegerField()
    progress_percent = serializers.IntegerField()


class LessonBriefSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    slug = serializers.CharField()
    title = serializers.CharField()
    summary = serializers.CharField()
    duration_minutes = serializers.IntegerField()
    status = serializers.CharField(allow_null=True)
    quiz_score = serializers.IntegerField(allow_null=True)


class CourseDetailSerializer(CourseSerializer):
    lessons = LessonBriefSerializer(many=True)


class LessonDetailSerializer(LessonBriefSerializer):
    content = serializers.CharField()
    course_slug = serializers.CharField()
    quiz = serializers.ListField(child=serializers.DictField())
    next_lesson_id = serializers.UUIDField(allow_null=True)


class CompleteSerializer(serializers.Serializer):
    answers = serializers.ListField(child=serializers.IntegerField(min_value=0), required=False, default=list)


class CompleteResultSerializer(serializers.Serializer):
    passed = serializers.BooleanField()
    score = serializers.IntegerField()
    correct = serializers.ListField(child=serializers.BooleanField())
    status = serializers.CharField()


class ProgressSerializer(serializers.Serializer):
    lessons_total = serializers.IntegerField()
    lessons_completed = serializers.IntegerField()
    progress_percent = serializers.IntegerField()
    achievements = serializers.ListField(child=serializers.DictField())


class TutorQuestionSerializer(serializers.Serializer):
    question = serializers.CharField(max_length=4000)


class TutorAnswerSerializer(serializers.Serializer):
    answer = serializers.CharField()
    thread_id = serializers.UUIDField()


def _progress_map(user) -> dict:
    return {p.lesson_id: p for p in LessonProgress.objects.filter(user=user)}


def _course_payload(course, lessons, progress, lang) -> dict:
    done = sum(1 for lesson in lessons if getattr(progress.get(lesson.pk), "status", None) == "completed")
    return {
        "id": course.pk, "slug": course.slug, "title": localized(course.title, lang),
        "description": localized(course.description, lang), "level": course.level, "icon": course.icon,
        "color": course.color, "lessons_total": len(lessons), "lessons_completed": done,
        "progress_percent": int(done / len(lessons) * 100) if lessons else 0,
    }


def _lesson_brief(lesson, progress, lang) -> dict:
    record = progress.get(lesson.pk)
    return {"id": lesson.pk, "slug": lesson.slug, "title": localized(lesson.title, lang),
            "summary": localized(lesson.summary, lang), "duration_minutes": lesson.duration_minutes,
            "status": record.status if record else None, "quiz_score": record.quiz_score if record else None}


class CourseListView(APIView):
    @extend_schema(tags=TAG, summary="Courses with my progress", responses={200: CourseSerializer(many=True)})
    def get(self, request):
        lang, progress = get_request_language(request), _progress_map(request.user)
        courses = Course.objects.filter(is_published=True).prefetch_related("lessons")
        return Response([_course_payload(c, [x for x in c.lessons.all() if x.is_published], progress, lang)
                         for c in courses])


class CourseDetailView(APIView):
    @extend_schema(tags=TAG, summary="Course with lessons", responses={200: CourseDetailSerializer})
    def get(self, request, slug):
        course = Course.objects.filter(slug=slug, is_published=True).first()
        if course is None:
            raise AppError("common.not_found", 404)
        lang, progress = get_request_language(request), _progress_map(request.user)
        lessons = list(course.lessons.filter(is_published=True))
        return Response({**_course_payload(course, lessons, progress, lang),
                         "lessons": [_lesson_brief(x, progress, lang) for x in lessons]})


class LessonDetailView(APIView):
    @extend_schema(tags=TAG, summary="Lesson content (marks it as started)", responses={200: LessonDetailSerializer})
    def get(self, request, lesson_id):
        lesson = Lesson.objects.select_related("course").filter(pk=lesson_id, is_published=True).first()
        if lesson is None:
            raise AppError("common.not_found", 404)
        LessonProgress.objects.get_or_create(user=request.user, lesson=lesson)
        lang = get_request_language(request)
        following = (Lesson.objects.filter(course=lesson.course, order__gt=lesson.order, is_published=True)
                     .order_by("order").first()
                     or Lesson.objects.filter(course__order__gt=lesson.course.order, is_published=True)
                     .order_by("course__order", "order").first())
        quiz = [{"question": localized(item["question"], lang),
                 "options": [localized(o, lang) for o in item["options"]]} for item in lesson.quiz]
        return Response({**_lesson_brief(lesson, _progress_map(request.user), lang),
                         "content": localized(lesson.content, lang), "course_slug": lesson.course.slug, "quiz": quiz,
                         "next_lesson_id": following.pk if following else None})


class LessonCompleteView(APIView):
    @extend_schema(tags=TAG, summary="Complete a lesson (submit quiz answers)", request=CompleteSerializer,
                   responses={200: CompleteResultSerializer})
    def post(self, request, lesson_id):
        lesson = Lesson.objects.filter(pk=lesson_id, is_published=True).first()
        if lesson is None:
            raise AppError("common.not_found", 404)
        serializer = CompleteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        answers = serializer.validated_data["answers"]
        correct = [index < len(answers) and answers[index] == item["answer"] for index, item in enumerate(lesson.quiz)]
        score = int(sum(correct) / len(correct) * 100) if correct else 100
        passed = score >= PASS_SCORE
        record, _ = LessonProgress.objects.get_or_create(user=request.user, lesson=lesson)
        record.quiz_score = max(score, record.quiz_score or 0)
        if passed:
            record.status = LessonProgress.Status.COMPLETED
            record.completed_at = record.completed_at or timezone.now()
        record.save()
        return Response({"passed": passed, "score": score, "correct": correct, "status": record.status})


class ProgressView(APIView):
    @extend_schema(tags=TAG, summary="My learning progress and achievements", responses={200: ProgressSerializer})
    def get(self, request):
        from apps.common.i18n import L

        lang = get_request_language(request)
        total = Lesson.objects.filter(is_published=True, course__is_published=True).count()
        done_ids = set(LessonProgress.objects.filter(user=request.user, status="completed")
                       .values_list("lesson_id", flat=True))
        completed = len(done_ids)
        finished_courses = [
            c for c in Course.objects.filter(is_published=True).prefetch_related("lessons")
            if c.lessons.all() and {x.pk for x in c.lessons.all() if x.is_published} <= done_ids
        ]
        achievements = []
        if completed >= 1:
            achievements.append({"code": "first_step", "emoji": "🌱",
                                 "title": localized(L("First step", "Первый шаг", "Қадами аввал"), lang)})
        if completed >= 5:
            achievements.append({"code": "fast_learner", "emoji": "⚡",
                                 "title": localized(L("Fast learner", "Быстрый ученик", "Омӯзандаи зуд"), lang)})
        for course in finished_courses:
            achievements.append({"code": f"course:{course.slug}", "emoji": "🏆",
                                 "title": localized(course.title, lang)})
        if total and completed >= total:
            achievements.append({"code": "botdelus_master", "emoji": "🎓",
                                 "title": localized(L("BotDelus master", "Мастер BotDelus", "Устоди BotDelus"), lang)})
        return Response({"lessons_total": total, "lessons_completed": completed,
                         "progress_percent": int(completed / total * 100) if total else 0,
                         "achievements": achievements})


class LessonTutorView(APIView):
    throttle_classes = [AIThrottle]

    @extend_schema(tags=TAG, summary="🤖 Ask the AI tutor about this lesson", request=TutorQuestionSerializer,
                   responses={200: TutorAnswerSerializer})
    def post(self, request, lesson_id):
        from apps.ai.assistant import send_message
        from apps.ai.models import AssistantThread
        from apps.workspaces.services import resolve_workspace

        lesson = Lesson.objects.filter(pk=lesson_id, is_published=True).first()
        if lesson is None:
            raise AppError("common.not_found", 404)
        serializer = TutorQuestionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        lang = get_request_language(request)
        workspace, _ = resolve_workspace(request)
        thread = (AssistantThread.objects.filter(user=request.user, mode="tutor", context__lesson_id=str(lesson.pk),
                                                 language=lang).first()
                  or AssistantThread.objects.create(user=request.user, workspace=workspace, mode="tutor", language=lang,
                                                    title=localized(lesson.title, lang)[:160],
                                                    context={"lesson_id": str(lesson.pk)}))
        _, answer = send_message(thread, request.user, serializer.validated_data["question"])
        return Response({"answer": answer.content, "thread_id": thread.pk})
