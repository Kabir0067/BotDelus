from django.urls import path

from . import views

urlpatterns = [
    path("academy/courses/", views.CourseListView.as_view(), name="academy-courses"),
    path("academy/courses/<slug:slug>/", views.CourseDetailView.as_view(), name="academy-course"),
    path("academy/lessons/<uuid:lesson_id>/", views.LessonDetailView.as_view(), name="academy-lesson"),
    path("academy/lessons/<uuid:lesson_id>/complete/", views.LessonCompleteView.as_view(), name="academy-lesson-complete"),
    path("academy/lessons/<uuid:lesson_id>/ask/", views.LessonTutorView.as_view(), name="academy-lesson-ask"),
    path("academy/progress/", views.ProgressView.as_view(), name="academy-progress"),
]
