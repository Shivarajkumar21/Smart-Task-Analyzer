from rest_framework import serializers

from .models import Task, TaskRecord


class TaskInputSerializer(serializers.Serializer):
    """Validates raw task payloads sent from the frontend."""

    task_id = serializers.CharField(required=False, allow_blank=True)
    id = serializers.CharField(required=False, allow_blank=True)
    title = serializers.CharField(max_length=255)
    due_date = serializers.DateField(required=False, allow_null=True)
    estimated_hours = serializers.FloatField(min_value=0.1)
    importance = serializers.IntegerField(min_value=1, max_value=10)
    dependencies = serializers.ListField(
        child=serializers.CharField(), required=False, allow_empty=True
    )

    def validate(self, attrs):
        identifier = attrs.get("task_id") or attrs.get("id")
        if not identifier:
            raise serializers.ValidationError(
                "Each task must include a 'task_id' (or legacy 'id')."
            )
        attrs["task_id"] = identifier
        attrs.pop("id", None)
        attrs["dependencies"] = attrs.get("dependencies") or []
        return attrs


class TaskAnalysisRequestSerializer(serializers.Serializer):
    strategy = serializers.ChoiceField(
        choices=[choice[0] for choice in TaskRecord.STRATEGY_CHOICES],
        default="smart_balance",
    )
    preferences = serializers.DictField(
        child=serializers.FloatField(min_value=0.0, max_value=1.0),
        required=False,
        help_text="Optional custom weights for urgency/importance/effort/dependencies.",
    )
    tasks = TaskInputSerializer(many=True, allow_empty=False)


class TaskAnalysisResponseSerializer(serializers.ModelSerializer):
    class Meta:
        model = TaskRecord
        fields = [
            "task_id",
            "title",
            "due_date",
            "estimated_hours",
            "importance",
            "dependencies",
            "score",
            "strategy",
            "explanation",
            "urgency_component",
            "importance_component",
            "effort_component",
            "dependency_component",
        ]


class PersistentTaskSerializer(serializers.ModelSerializer):
    dependencies = serializers.ListField(
        child=serializers.CharField(), required=False, allow_empty=True
    )

    class Meta:
        model = Task
        fields = [
            "id",
            "task_id",
            "title",
            "due_date",
            "estimated_hours",
            "importance",
            "dependencies",
            "created_at",
            "updated_at",
        ]

    def validate_dependencies(self, value):
        return value or []

    def validate_task_id(self, value):
        cleaned = value.strip()
        if not cleaned:
            raise serializers.ValidationError("Task ID cannot be blank.")
        return cleaned

    def validate(self, attrs):
        attrs = super().validate(attrs)
        dependencies = attrs.get("dependencies") or []
        task_id = attrs.get("task_id") or (
            self.instance.task_id if self.instance else None
        )
        missing = [
            dep
            for dep in dependencies
            if dep != task_id and not Task.objects.filter(task_id=dep).exists()
        ]
        if missing:
            raise serializers.ValidationError(
                {"dependencies": f"Unknown dependency IDs: {', '.join(missing)}"}
            )
        return attrs


class TaskFeedbackSerializer(serializers.Serializer):
    analysis_id = serializers.UUIDField()
    task_id = serializers.CharField()
    helpful = serializers.BooleanField()

    def validate(self, attrs):
        analysis_id = attrs["analysis_id"]
        task_id = attrs["task_id"]
        try:
            attrs["record"] = TaskRecord.objects.get(
                analysis_id=analysis_id, task_id=task_id
            )
        except TaskRecord.DoesNotExist:
            raise serializers.ValidationError(
                "Unable to find the analyzed task for feedback."
            )
        return attrs

