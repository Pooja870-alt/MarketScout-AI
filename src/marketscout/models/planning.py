"""Research objectives, dynamic tasks, and mutable research plan models."""

from enum import Enum

from pydantic import BaseModel, Field


class Priority(str, Enum):
    """Priority ranking for objectives, tasks, and detected gaps."""

    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class TaskStatus(str, Enum):
    """Execution lifecycle status for a research task."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    SKIPPED = "skipped"
    FAILED = "failed"


class ObjectiveStatus(str, Enum):
    """Coverage status for a high-level research objective."""

    UNEXPLORED = "unexplored"
    PARTIAL = "partial"
    SATISFIED = "satisfied"
    UNRESOLVED = "unresolved"


class ResearchObjective(BaseModel):
    """A high-level goal the agent is trying to satisfy during research."""

    id: str = Field(..., min_length=1)
    title: str = Field(..., min_length=1)
    dimension: str = Field(..., min_length=1)
    questions: list[str] = Field(default_factory=list)
    expected_information: list[str] = Field(default_factory=list)
    priority: Priority = Priority.MEDIUM
    coverage_score: float = Field(default=0.0, ge=0.0, le=1.0)
    status: ObjectiveStatus = ObjectiveStatus.UNEXPLORED


class ResearchTask(BaseModel):
    """A concrete search/investigation unit derived from an objective or gap."""

    id: str = Field(..., min_length=1)
    objective_id: str = Field(..., min_length=1)
    dimension: str = Field(..., min_length=1)
    query: str = Field(..., min_length=1)
    expected_information: str = ""
    priority: Priority = Priority.MEDIUM
    preferred_tool_hints: list[str] = Field(default_factory=list)
    target_entity_ids: list[str] = Field(default_factory=list)
    status: TaskStatus = TaskStatus.PENDING
    created_in_iteration: int = Field(default=0, ge=0)
    rationale: str = ""


class ResearchPlan(BaseModel):
    """Tracks all planned, active, completed, and replanned research tasks."""

    tasks: list[ResearchTask] = Field(default_factory=list)
    revision_count: int = Field(default=0, ge=0)

    def pending_tasks(self) -> list[ResearchTask]:
        """Return pending tasks ordered from highest to lowest priority."""
        order = {Priority.HIGH: 0, Priority.MEDIUM: 1, Priority.LOW: 2}
        return sorted(
            (task for task in self.tasks if task.status == TaskStatus.PENDING),
            key=lambda task: (order[task.priority], task.created_in_iteration),
        )

    def add_tasks(self, new_tasks: list[ResearchTask], is_replan: bool = False) -> None:
        """Append new tasks and bump revision_count when triggered by replanning."""
        existing_ids = {task.id for task in self.tasks}
        added = False
        for task in new_tasks:
            if task.id not in existing_ids:
                self.tasks.append(task)
                existing_ids.add(task.id)
                added = True
        if is_replan and added:
            self.revision_count += 1

    def get_task(self, task_id: str) -> ResearchTask | None:
        """Look up a task by its ID."""
        for task in self.tasks:
            if task.id == task_id:
                return task
        return None

    def mark_task_status(self, task_id: str, status: TaskStatus) -> bool:
        """Update a task's status; returns True if the task was found."""
        task = self.get_task(task_id)
        if task is None:
            return False
        task.status = status
        return True
