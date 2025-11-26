from datetime import date, datetime, timedelta, timezone
from unittest import mock
from uuid import uuid4

from django.test import TestCase

from tasks.models import TaskRecord, UserPreference
from tasks.services.scoring import (
    TaskData,
    TaskValidationError,
    calculate_priority_scores,
)
from tasks.views import _rebalance_preferences


class PriorityScoringTests(TestCase):
    def make_task(
        self,
        task_id: str,
        *,
        due_in_days: int = 3,
        hours: float = 3.0,
        importance: int = 5,
        dependencies=None,
    ) -> TaskData:
        due_date = (
            date.today() + timedelta(days=due_in_days)
            if due_in_days is not None
            else None
        )
        return TaskData(
            task_id=task_id,
            title=f"Task {task_id}",
            due_date=due_date,
            estimated_hours=hours,
            importance=importance,
            dependencies=dependencies or [],
        )

    def test_overdue_tasks_score_higher(self):
        overdue = TaskData(
            task_id="OVERDUE",
            title="Overdue Task",
            due_date=date.today() - timedelta(days=1),
            estimated_hours=2,
            importance=6,
            dependencies=[],
        )
        upcoming = self.make_task("UPCOMING", due_in_days=5, hours=2, importance=6)

        results = calculate_priority_scores(
            [overdue, upcoming], strategy="smart_balance"
        )

        self.assertEqual(results[0].task.task_id, "OVERDUE")
        self.assertGreater(results[0].score, results[1].score)

    def test_fastest_wins_prefers_low_effort(self):
        slow = self.make_task("SLOW", hours=8, importance=8, due_in_days=2)
        quick = self.make_task("QUICK", hours=2, importance=8, due_in_days=2)

        results = calculate_priority_scores([slow, quick], strategy="fastest_wins")

        self.assertEqual(results[0].task.task_id, "QUICK")
        self.assertGreater(results[0].score, results[1].score)

    def test_detects_circular_dependencies(self):
        first = self.make_task("A", dependencies=["B"])
        second = self.make_task("B", dependencies=["A"])

        with self.assertRaises(TaskValidationError):
            calculate_priority_scores([first, second])

    @mock.patch("tasks.services.scoring.timezone")
    def test_weekend_due_date_rolls_to_next_weekday(self, mock_timezone):
        mock_timezone.now.return_value = datetime(2025, 1, 3, tzinfo=timezone.utc)  # Friday
        saturday_task = TaskData(
            task_id="SAT",
            title="Weekend deadline",
            due_date=date(2025, 1, 4),
            estimated_hours=2,
            importance=6,
            dependencies=[],
        )
        monday_task = TaskData(
            task_id="MON",
            title="Week start",
            due_date=date(2025, 1, 6),
            estimated_hours=2,
            importance=6,
            dependencies=[],
        )
        tuesday_task = TaskData(
            task_id="TUE",
            title="Next week",
            due_date=date(2025, 1, 7),
            estimated_hours=2,
            importance=6,
            dependencies=[],
        )

        results = calculate_priority_scores([saturday_task, monday_task, tuesday_task])
        score_map = {entry.task.task_id: entry.score for entry in results}
        self.assertAlmostEqual(score_map["SAT"], score_map["MON"])
        self.assertGreater(score_map["SAT"], score_map["TUE"])


class LearningSystemTests(TestCase):
    def setUp(self):
        self.pref = UserPreference.objects.create(
            urgency=0.4, importance=0.35, effort=0.15, dependencies=0.1
        )

    def test_helpful_feedback_boosts_dominant_metric(self):
        record = TaskRecord.objects.create(
            analysis_id=uuid4(),
            task_id="A",
            title="Task A",
            due_date=None,
            estimated_hours=2,
            importance=6,
            dependencies=[],
            score=90,
            strategy="smart_balance",
            explanation="",
            urgency_component=0.6,
            importance_component=0.2,
            effort_component=0.1,
            dependency_component=0.1,
        )
        original = self.pref.urgency
        _rebalance_preferences(self.pref, record, True)
        self.assertGreater(self.pref.urgency, original)

    def test_unhelpful_feedback_dials_back_metric(self):
        record = TaskRecord.objects.create(
            analysis_id=uuid4(),
            task_id="B",
            title="Task B",
            due_date=None,
            estimated_hours=2,
            importance=6,
            dependencies=[],
            score=80,
            strategy="smart_balance",
            explanation="",
            urgency_component=0.1,
            importance_component=0.6,
            effort_component=0.2,
            dependency_component=0.1,
        )
        original = self.pref.importance
        _rebalance_preferences(self.pref, record, False)
        self.assertLess(self.pref.importance, original)



