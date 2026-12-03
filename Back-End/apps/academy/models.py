from django.conf import settings
from django.db import models

from apps.common.models import BaseModel


class Course(BaseModel):
    class Level(models.TextChoices):
        BEGINNER = "beginner", "Beginner"
        INTERMEDIATE = "intermediate", "Intermediate"
        ADVANCED = "advanced", "Advanced"

    slug = models.SlugField(max_length=80, unique=True)
    title = models.JSONField(default=dict)
    description = models.JSONField(default=dict)
    level = models.CharField(max_length=12, choices=Level.choices, default=Level.BEGINNER)
    icon = models.CharField(max_length=40, default="book")
    color = models.CharField(max_length=7, default="#5b4cf0")
    order = models.PositiveSmallIntegerField(default=0)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return self.slug


class Lesson(BaseModel):
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name="lessons")
    slug = models.SlugField(max_length=80)
    title = models.JSONField(default=dict)
    summary = models.JSONField(default=dict)
    content = models.JSONField(default=dict, help_text='Markdown per language: {"en": "...", "ru": "..."}')
    order = models.PositiveSmallIntegerField(default=0)
    duration_minutes = models.PositiveSmallIntegerField(default=5)
    quiz = models.JSONField(default=list, blank=True)
    is_published = models.BooleanField(default=True)

    class Meta:
        ordering = ["course__order", "order"]
        constraints = [models.UniqueConstraint(fields=["course", "slug"], name="uniq_course_lesson")]

    def __str__(self):
        return f"{self.course.slug}/{self.slug}"


class LessonProgress(BaseModel):
    class Status(models.TextChoices):
        STARTED = "started", "Started"
        COMPLETED = "completed", "Completed"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="lesson_progress")
    lesson = models.ForeignKey(Lesson, on_delete=models.CASCADE, related_name="progress")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.STARTED)
    quiz_score = models.PositiveSmallIntegerField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "lesson"], name="uniq_user_lesson")]
