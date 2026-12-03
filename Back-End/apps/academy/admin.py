from django.contrib import admin

from .models import Course, Lesson, LessonProgress


class LessonInline(admin.StackedInline):
    model = Lesson
    extra = 0
    fields = ("slug", "order", "title", "summary", "content", "duration_minutes", "quiz", "is_published")


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("slug", "level", "order", "is_published")
    inlines = [LessonInline]


@admin.register(LessonProgress)
class LessonProgressAdmin(admin.ModelAdmin):
    list_display = ("user", "lesson", "status", "quiz_score", "completed_at")
    list_filter = ("status",)
