from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Dict, Iterable, List, Optional
from uuid import UUID, uuid4

from django.utils import timezone


class TaskValidationError(ValueError):
    """Raised when incoming task data is inconsistent."""


@dataclass(frozen=True)
class TaskData:
    task_id: str
    title: str
    due_date: Optional[date]
    estimated_hours: float
    importance: int
    dependencies: List[str]


@dataclass
class ScoredTask:
    analysis_id: UUID
    task: TaskData
    score: float
    strategy: str
    explanation: str
    urgency_component: float
    importance_component: float
    effort_component: float
    dependency_component: float

    def as_dict(self) -> Dict:
        return {
            "analysis_id": str(self.analysis_id),
            "task_id": self.task.task_id,
            "title": self.task.title,
            "due_date": self.task.due_date,
            "estimated_hours": self.task.estimated_hours,
            "importance": self.task.importance,
            "dependencies": self.task.dependencies,
            "score": self.score,
            "strategy": self.strategy,
            "explanation": self.explanation,
            "urgency_component": self.urgency_component,
            "importance_component": self.importance_component,
            "effort_component": self.effort_component,
            "dependency_component": self.dependency_component,
        }


STRATEGY_WEIGHTS: Dict[str, Dict[str, float]] = {
    "smart_balance": {
        "urgency": 0.4,
        "importance": 0.35,
        "effort": 0.15,
        "dependencies": 0.1,
    },
    "fastest_wins": {
        "urgency": 0.15,
        "importance": 0.2,
        "effort": 0.45,
        "dependencies": 0.2,
    },
    "high_impact": {
        "urgency": 0.25,
        "importance": 0.55,
        "effort": 0.05,
        "dependencies": 0.15,
    },
    "deadline_driven": {
        "urgency": 0.55,
        "importance": 0.25,
        "effort": 0.05,
        "dependencies": 0.15,
    },
}


def calculate_priority_scores(
    tasks: Iterable[TaskData],
    strategy: str = "smart_balance",
    preferences: Optional[Dict[str, float]] = None,
) -> List[ScoredTask]:
    task_list = list(tasks)
    if not task_list:
        raise TaskValidationError("Please provide at least one task to analyze.")

    _validate_unique_ids(task_list)
    _validate_dependencies(task_list)

    today = timezone.now().date()
    dependents_map = _build_dependents_map(task_list)
    dependent_values = list(dependents_map.values()) or [0]
    max_dependents = max(dependent_values) or 1
    max_hours = max((task.estimated_hours for task in task_list), default=1.0) or 1.0

    resolved_weights = _resolve_weights(strategy, preferences)
    analysis_id = uuid4()

    scored_tasks: List[ScoredTask] = []
    for task in task_list:
        urgency_score = _compute_urgency(task.due_date, today)
        importance_score = task.importance / 10
        effort_score = _compute_effort(task.estimated_hours, max_hours)
        dependency_score = dependents_map.get(task.task_id, 0) / max_dependents

        composite_score = (
            urgency_score * resolved_weights["urgency"]
            + importance_score * resolved_weights["importance"]
            + effort_score * resolved_weights["effort"]
            + dependency_score * resolved_weights["dependencies"]
        )
        final_score = round(composite_score * 100, 2)

        explanation = _build_explanation(
            task=task,
            urgency=urgency_score,
            importance=importance_score,
            effort=effort_score,
            dependency=dependency_score,
            strategy=strategy,
        )

        scored_tasks.append(
            ScoredTask(
                analysis_id=analysis_id,
                task=task,
                score=final_score,
                strategy=strategy,
                explanation=explanation,
                urgency_component=urgency_score * resolved_weights["urgency"],
                importance_component=importance_score * resolved_weights["importance"],
                effort_component=effort_score * resolved_weights["effort"],
                dependency_component=dependency_score
                * resolved_weights["dependencies"],
            )
        )

    scored_tasks.sort(key=lambda entry: entry.score, reverse=True)
    return scored_tasks


def _resolve_weights(strategy: str, overrides: Optional[Dict[str, float]]) -> Dict[str, float]:
    base = STRATEGY_WEIGHTS.get(strategy, STRATEGY_WEIGHTS["smart_balance"]).copy()
    if not overrides:
        return base

    for key in ("urgency", "importance", "effort", "dependencies"):
        if key in overrides:
            base[key] = overrides[key]

    total = sum(base.values())
    if total == 0:
        raise TaskValidationError("Weight overrides must add up to more than zero.")
    return {metric: weight / total for metric, weight in base.items()}


def _validate_unique_ids(tasks: List[TaskData]) -> None:
    seen = set()
    for task in tasks:
        if task.task_id in seen:
            raise TaskValidationError(f"Duplicate task_id detected: {task.task_id}")
        seen.add(task.task_id)


def _validate_dependencies(tasks: List[TaskData]) -> None:
    task_ids = {task.task_id for task in tasks}
    graph = {task.task_id: list(task.dependencies) for task in tasks}

    for task in tasks:
        for dep in task.dependencies:
            if dep not in task_ids:
                raise TaskValidationError(
                    f"Task '{task.task_id}' references missing dependency '{dep}'."
                )

    visited: Dict[str, str] = {}

    def dfs(node: str, stack: List[str]) -> None:
        visited[node] = "visiting"
        stack.append(node)
        for neighbor in graph.get(node, []):
            state = visited.get(neighbor)
            if state == "visiting":
                cycle = " -> ".join(stack + [neighbor])
                raise TaskValidationError(f"Circular dependency detected: {cycle}")
            if state != "visited":
                dfs(neighbor, stack)
        stack.pop()
        visited[node] = "visited"

    for node in graph:
        if visited.get(node) != "visited":
            dfs(node, [])


def _build_dependents_map(tasks: List[TaskData]) -> Dict[str, int]:
    adjacency: Dict[str, List[str]] = {task.task_id: [] for task in tasks}
    for task in tasks:
        for dependency in task.dependencies:
            adjacency.setdefault(dependency, []).append(task.task_id)

    cache: Dict[str, int] = {}

    def count_dependents(node: str, trail: Optional[set] = None) -> int:
        if node in cache:
            return cache[node]
        total = 0
        for dependent in adjacency.get(node, []):
            if trail and dependent in trail:
                continue
            nested_trail = (trail or set()).copy()
            nested_trail.add(dependent)
            total += 1 + count_dependents(dependent, nested_trail)
        cache[node] = total
        return total

    return {node: count_dependents(node) for node in adjacency}


def _compute_urgency(due_date: Optional[date], today: date) -> float:
    if not due_date:
        return 0.5

    days_delta = (due_date - today).days
    if days_delta < 0:
        return min(1.5, 1.0 + abs(days_delta) * 0.05)
    if days_delta == 0:
        return 1.1

    business_delta = _business_days_between(today, due_date)

    if business_delta <= 1:
        return 1.0
    if business_delta <= 3:
        return 0.9
    if business_delta <= 7:
        return 0.75
    if business_delta <= 15:
        return 0.6
    return 0.45


def _business_days_between(start: date, end: date) -> int:
    """Counts weekdays between two dates, skipping weekends and rolling weekend deadlines."""
    if end <= start:
        return 0
    effective_end = end
    if end.weekday() >= 5:
        days_to_monday = 7 - end.weekday()
        effective_end = end + timedelta(days=days_to_monday)

    delta = 0
    cursor = start
    while cursor < effective_end:
        cursor += timedelta(days=1)
        if cursor.weekday() < 5:  # Monday=0
            delta += 1
    return max(delta, 0)


def _compute_effort(estimated_hours: float, max_hours: float) -> float:
    normalized = min(estimated_hours / max_hours, 1.0)
    return round(1.0 - normalized, 3)


def _build_explanation(
    task: TaskData,
    urgency: float,
    importance: float,
    effort: float,
    dependency: float,
    strategy: str,
) -> str:
    due_fragment = "No due date specified."
    if task.due_date:
        delta = (task.due_date - timezone.now().date()).days
        if delta < 0:
            due_fragment = f"Overdue by {abs(delta)} day(s)."
        elif delta == 0:
            due_fragment = "Due today."
        else:
            due_fragment = f"Due in {delta} day(s)."

    parts = [
        f"{due_fragment}",
        f"Importance contributes {importance:.2f}.",
        f"Effort score {effort:.2f} favors quicker completion.",
    ]

    if dependency > 0:
        parts.append(
            f"Blocks {dependency:.0%} of remaining workflow, boosting its priority."
        )
    parts.append(f"Strategy '{strategy}' weights were applied.")
    return " ".join(parts)

