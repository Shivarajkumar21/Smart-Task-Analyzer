from django.contrib import admin

from .models import Task, TaskRecord


@admin.register(TaskRecord)
class TaskRecordAdmin(admin.ModelAdmin):
    list_display = (
        "title",
        "task_id",
        "strategy",
        "score",
        "analysis_id",
        "created_at",
    )
    list_filter = ("strategy", "created_at")
    search_fields = ("title", "task_id", "analysis_id")


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = (
        "task_id",
        "title",
        "due_date",
        "estimated_hours",
        "importance",
        "created_at",
    )
    search_fields = ("task_id", "title")
