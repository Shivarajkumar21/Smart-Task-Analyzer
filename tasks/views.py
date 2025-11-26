from uuid import UUID

from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.generic import TemplateView
from rest_framework import status, viewsets
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Task, TaskFeedback, TaskRecord, UserPreference
from .serializers import (
    PersistentTaskSerializer,
    TaskAnalysisRequestSerializer,
    TaskAnalysisResponseSerializer,
    TaskFeedbackSerializer,
)
from .services.scoring import TaskData, TaskValidationError, calculate_priority_scores


@method_decorator(ensure_csrf_cookie, name="dispatch")
class FrontendAppView(TemplateView):
    template_name = "index.html"


class TaskAnalysisView(APIView):
    """Analyzes submitted tasks and stores the scoring snapshot."""

    def post(self, request):
        serializer = TaskAnalysisRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data
        strategy = payload["strategy"]
        preferences_payload = payload.get("preferences")

        active_preferences = preferences_payload
        if not active_preferences:
            pref_obj, _ = UserPreference.objects.get_or_create(
                id=1,
                defaults={
                    "urgency": 0.4,
                    "importance": 0.35,
                    "effort": 0.15,
                    "dependencies": 0.1,
                },
            )
            active_preferences = pref_obj.as_weights()

        tasks = [
            TaskData(
                task_id=item["task_id"],
                title=item["title"],
                due_date=item.get("due_date"),
                estimated_hours=item["estimated_hours"],
                importance=item["importance"],
                dependencies=item.get("dependencies", []),
            )
            for item in payload["tasks"]
        ]

        try:
            scored = calculate_priority_scores(
                tasks,
                strategy=strategy,
                preferences=active_preferences,
            )
        except TaskValidationError as exc:
            raise ValidationError({"detail": str(exc)})

        analysis_id = scored[0].analysis_id
        TaskRecord.objects.filter(analysis_id=analysis_id).delete()
        TaskRecord.objects.bulk_create(
            [
                TaskRecord(
                    analysis_id=analysis_id,
                    task_id=entry.task.task_id,
                    title=entry.task.title,
                    due_date=entry.task.due_date,
                    estimated_hours=entry.task.estimated_hours,
                    importance=entry.task.importance,
                    dependencies=entry.task.dependencies,
                    score=entry.score,
                    strategy=entry.strategy,
                    explanation=entry.explanation,
                    urgency_component=entry.urgency_component,
                    importance_component=entry.importance_component,
                    effort_component=entry.effort_component,
                    dependency_component=entry.dependency_component,
                )
                for entry in scored
            ]
        )

        response_data = TaskAnalysisResponseSerializer(
            TaskRecord.objects.filter(analysis_id=analysis_id).order_by("-score"),
            many=True,
        ).data

        return Response(
            {
                "analysis_id": str(analysis_id),
                "strategy": strategy,
                "tasks": response_data,
            },
            status=status.HTTP_200_OK,
        )


class TaskSuggestionView(APIView):
    """Returns the top three tasks from the latest (or requested) analysis."""

    def get(self, request):
        query_id = request.query_params.get("analysis_id")
        strategy = request.query_params.get("strategy")

        queryset = TaskRecord.objects.all()
        analysis_id = None

        if query_id:
            try:
                lookup_id = UUID(query_id)
            except ValueError as exc:
                raise ValidationError({"analysis_id": f"Invalid UUID: {exc}"})
            queryset = queryset.filter(analysis_id=lookup_id)
            analysis_id = lookup_id
        else:
            latest = (
                queryset.order_by("-created_at")
                .values_list("analysis_id", flat=True)
                .first()
            )
            if not latest:
                return Response(
                    {"detail": "No previous analyses found. Submit tasks first."},
                    status=status.HTTP_404_NOT_FOUND,
                )
            analysis_id = latest
            queryset = queryset.filter(analysis_id=latest)

        if strategy:
            queryset = queryset.filter(strategy=strategy)

        top_records = list(queryset.order_by("-score")[:3])
        if not top_records:
            return Response(
                {"detail": "No tasks available for the provided analysis."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serialized = TaskAnalysisResponseSerializer(top_records, many=True).data
        now = timezone.now().isoformat()

        return Response(
            {
                "analysis_id": str(analysis_id),
                "generated_at": now,
                "tasks": serialized,
            },
            status=status.HTTP_200_OK,
        )


class TaskFeedbackView(APIView):
    """Captures whether a suggested task was helpful and adapts weights."""

    def post(self, request):
        serializer = TaskFeedbackSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        record = serializer.validated_data["record"]
        helpful = serializer.validated_data["helpful"]

        TaskFeedback.objects.create(
            analysis_id=record.analysis_id,
            task_id=record.task_id,
            strategy=record.strategy,
            helpful=helpful,
        )

        pref_obj, _ = UserPreference.objects.get_or_create(
            id=1,
            defaults={
                "urgency": 0.4,
                "importance": 0.35,
                "effort": 0.15,
                "dependencies": 0.1,
            },
        )
        _rebalance_preferences(pref_obj, record, helpful)

        return Response(
            {
                "detail": "Feedback recorded. Future analyses will adapt automatically.",
                "weights": pref_obj.as_weights(),
            },
            status=status.HTTP_201_CREATED,
        )


class PersistentTaskViewSet(viewsets.ModelViewSet):
    """CRUD endpoints for managing persisted tasks."""

    queryset = Task.objects.all().order_by("-created_at")
    serializer_class = PersistentTaskSerializer


def _rebalance_preferences(preference: UserPreference, record: TaskRecord, helpful: bool):
    components = {
        "urgency": record.urgency_component,
        "importance": record.importance_component,
        "effort": record.effort_component,
        "dependencies": record.dependency_component,
    }
    focus_metric = max(components, key=components.get)
    delta = 0.03 if helpful else -0.03

    for metric in components.keys():
        current = getattr(preference, metric)
        updated = max(0.05, current + delta) if metric == focus_metric else current
        setattr(preference, metric, updated)

    total = preference.urgency + preference.importance + preference.effort + preference.dependencies
    if total == 0:
        preference.urgency, preference.importance, preference.effort, preference.dependencies = (
            0.4,
            0.35,
            0.15,
            0.1,
        )
    preference.save(update_fields=["urgency", "importance", "effort", "dependencies", "updated_at"])
