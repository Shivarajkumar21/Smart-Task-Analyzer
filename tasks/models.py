from django.db import models
import uuid


class Task(models.Model):
    """Persisted task definitions that users can manage via the UI."""

    task_id = models.CharField(max_length=64, unique=True)
    title = models.CharField(max_length=255)
    due_date = models.DateField(null=True, blank=True)
    estimated_hours = models.FloatField(default=1.0)
    importance = models.PositiveSmallIntegerField(default=5)
    dependencies = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.task_id}: {self.title}"


class TaskRecord(models.Model):
    """Stores the result of a single analysis run for later suggestions."""

    STRATEGY_CHOICES = [
        ("smart_balance", "Smart Balance"),
        ("fastest_wins", "Fastest Wins"),
        ("high_impact", "High Impact"),
        ("deadline_driven", "Deadline Driven"),
    ]

    analysis_id = models.UUIDField(default=uuid.uuid4, db_index=True)
    task_id = models.CharField(max_length=64)
    title = models.CharField(max_length=255)
    due_date = models.DateField(null=True, blank=True)
    estimated_hours = models.FloatField()
    importance = models.PositiveSmallIntegerField()
    dependencies = models.JSONField(default=list, blank=True)
    score = models.FloatField()
    urgency_component = models.FloatField(default=0.0)
    importance_component = models.FloatField(default=0.0)
    effort_component = models.FloatField(default=0.0)
    dependency_component = models.FloatField(default=0.0)
    strategy = models.CharField(max_length=32, choices=STRATEGY_CHOICES)
    explanation = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-score"]
        unique_together = ("analysis_id", "task_id")

    def __str__(self):
        return f"{self.title} ({self.task_id})"


class UserPreference(models.Model):
    """Stores adaptive weighting informed by feedback."""

    urgency = models.FloatField(default=0.4)
    importance = models.FloatField(default=0.35)
    effort = models.FloatField(default=0.15)
    dependencies = models.FloatField(default=0.1)
    updated_at = models.DateTimeField(auto_now=True)

    def as_weights(self):
        total = self.urgency + self.importance + self.effort + self.dependencies
        if total == 0:
            return {
                "urgency": 0.4,
                "importance": 0.35,
                "effort": 0.15,
                "dependencies": 0.1,
            }
        return {
            "urgency": self.urgency / total,
            "importance": self.importance / total,
            "effort": self.effort / total,
            "dependencies": self.dependencies / total,
        }


class TaskFeedback(models.Model):
    """Captures whether a suggested task was helpful for learning."""

    analysis_id = models.UUIDField()
    task_id = models.CharField(max_length=64)
    strategy = models.CharField(max_length=32, choices=TaskRecord.STRATEGY_CHOICES)
    helpful = models.BooleanField()
    submitted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-submitted_at"]

    def __str__(self):
        sentiment = "Helpful" if self.helpful else "Not helpful"
        return f"{self.task_id} ({sentiment})"
