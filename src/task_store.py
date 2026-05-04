# ==========================================
# OpenClaw Memory System - Config Loader
# ==========================================
import os

def _get_workspace():
    """获取工作目录: 环境变量 > 配置文件 > 默认"""
    env = os.environ.get("OPENCLAW_WORKSPACE")
    if env: return env
    for cp in [
        os.path.join(os.path.dirname(__file__), "..", "config", "memory_config.yaml"),
        os.path.join(os.path.dirname(__file__), "..", "..", "config", "memory_config.yaml"),
        os.path.expanduser("~/.openclaw/workspace/config/memory_config.yaml"),
    ]:
        if os.path.exists(cp):
            try:
                import yaml
                with open(cp) as f:
                    cfg = yaml.safe_load(f)
                    if cfg and "workspace" in cfg:
                        return cfg["workspace"]
            except: pass
    return os.environ.get("HOME", "/home/user") + "/.openclaw/workspace"

WORKSPACE = _get_workspace()

"""
Task Dependency Graph Storage System.

This module provides a task store that manages tasks with dependencies,
supporting dependency graph operations including cycle detection, task
completion propagation, and status tracking.
"""

import json
import threading
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional


class TaskStatus(Enum):
    """Enumeration of possible task statuses.

    Attributes:
        pending: Task is waiting to be started.
        active: Task is currently being worked on.
        blocked: Task cannot start until its dependencies are completed.
        completed: Task has been finished.
    """

    PENDING = "pending"
    ACTIVE = "active"
    BLOCKED = "blocked"
    COMPLETED = "completed"


@dataclass
class Task:
    """Represents a task in the dependency graph.

    Attributes:
        id: Unique identifier for the task.
        subject: Short title or summary of the task.
        description: Detailed description of what needs to be done.
        status: Current status of the task (pending/active/blocked/completed).
        blocks: List of task IDs that this task blocks (dependencies of other tasks).
        blocked_by: List of task IDs that block this task (this task's dependencies).
        owner: The person or entity responsible for the task.
        metadata: Additional key-value data associated with the task.
        goal_anchor_id: Optional ID of the goal anchor this task is associated with.
        checkpoint_ids: List of checkpoint IDs associated with this task.
        verification_status: Status of verification ("unverified" | "verified" | "flagged").
    """

    id: str
    subject: str
    description: str
    status: TaskStatus = TaskStatus.PENDING
    blocks: List[str] = field(default_factory=list)
    blocked_by: List[str] = field(default_factory=list)
    owner: str = ""
    metadata: Dict = field(default_factory=dict)
    goal_anchor_id: Optional[str] = None
    checkpoint_ids: List[str] = field(default_factory=list)
    verification_status: str = "unverified"

    def to_dict(self) -> dict:
        """Convert task to a dictionary for JSON serialization.

        Returns:
            Dictionary representation of the task.
        """
        return {
            "id": self.id,
            "subject": self.subject,
            "description": self.description,
            "status": self.status.value,
            "blocks": self.blocks,
            "blocked_by": self.blocked_by,
            "owner": self.owner,
            "metadata": self.metadata,
            "goal_anchor_id": self.goal_anchor_id,
            "checkpoint_ids": self.checkpoint_ids,
            "verification_status": self.verification_status,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Task":
        """Create a Task from a dictionary.

        Args:
            data: Dictionary containing task data.

        Returns:
            New Task instance.
        """
        return cls(
            id=data["id"],
            subject=data["subject"],
            description=data["description"],
            status=TaskStatus(data["status"]),
            blocks=data.get("blocks", []),
            blocked_by=data.get("blocked_by", []),
            owner=data.get("owner", ""),
            metadata=data.get("metadata", {}),
            goal_anchor_id=data.get("goal_anchor_id"),
            checkpoint_ids=data.get("checkpoint_ids", []),
            verification_status=data.get("verification_status", "unverified"),
        )


class CycleDetectedError(Exception):
    """Raised when a dependency cycle is detected."""

    pass


class TaskNotFoundError(Exception):
    """Raised when a task is not found."""

    pass


class TaskStore:
    """Thread-safe task store with dependency graph management.

    This class provides persistent storage for tasks in a dependency graph,
    with automatic status updates when dependencies are resolved.

    Attributes:
        workspace: Path to the workspace directory.
        storage_path: Path to the tasks.json file.
        tasks: Dictionary mapping task IDs to Task instances.
        lock: Threading lock for thread-safe operations.
    """

    def __init__(self, workspace: str) -> None:
        """Initialize the TaskStore.

        Args:
            workspace: Path to the workspace directory where tasks.json
                       will be stored in the .openclaw subdirectory.
        """
        self.workspace = Path(workspace)
        self.storage_path = self.workspace / ".openclaw" / "tasks.json"
        self.tasks: Dict[str, Task] = {}
        self.lock = threading.Lock()
        self._load()

    def _load(self) -> None:
        """Load tasks from persistent storage.

        Reads the tasks.json file from the .openclaw directory and
        populates the tasks dictionary. If the file doesn't exist,
        initializes with an empty task list.

        This method is called automatically during initialization.
        """
        if self.storage_path.exists():
            with open(self.storage_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                self.tasks = {
                    task_id: Task.from_dict(task_data)
                    for task_id, task_data in data.items()
                }
        else:
            self.tasks = {}

    def _save(self) -> None:
        """Save tasks to persistent storage.

        Writes the current tasks dictionary to the tasks.json file.
        Creates the .openclaw directory if it doesn't exist.

        This method should be called after any modification to ensure
        changes are persisted.
        """
        self.storage_path.parent.mkdir(parents=True, exist_ok=True)
        data = {task_id: task.to_dict() for task_id, task in self.tasks.items()}
        with open(self.storage_path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

    def _detect_cycle(self, new_task_id: str, blocked_by: List[str]) -> bool:
        """Detect if adding a dependency would create a cycle.

        Uses depth-first search to check if adding the specified
        dependencies would create a cycle in the dependency graph.

        Args:
            new_task_id: The ID of the task being created or modified.
            blocked_by: List of task IDs that the new task would depend on.

        Returns:
            True if a cycle would be created, False otherwise.
        """
        visited = set()
        path = set()

        def dfs(task_id: str) -> bool:
            """Check for cycles using DFS.

            Args:
                task_id: Current task ID to visit.

            Returns:
                True if a cycle is found, False otherwise.
            """
            if task_id in path:
                return True
            if task_id in visited:
                return False

            visited.add(task_id)
            path.add(task_id)

            if task_id in self.tasks:
                for dep_id in self.tasks[task_id].blocked_by:
                    if dfs(dep_id):
                        return True

            if task_id == new_task_id:
                for dep_id in blocked_by:
                    if dfs(dep_id):
                        return True

            path.remove(task_id)
            return False

        return dfs(new_task_id)

    def _validate_dependencies(self, blocked_by: List[str]) -> None:
        """Validate that all dependencies exist.

        Args:
            blocked_by: List of task IDs that must exist.

        Raises:
            TaskNotFoundError: If any dependency doesn't exist.
        """
        for dep_id in blocked_by:
            if dep_id not in self.tasks:
                raise TaskNotFoundError(f"Dependency task '{dep_id}' does not exist")

    def create_task(
        self,
        subject: str,
        description: str,
        blocked_by: Optional[List[str]] = None,
        owner: str = "",
        metadata: Optional[Dict] = None,
        goal_anchor_id: Optional[str] = None,
        checkpoint_ids: Optional[List[str]] = None,
        verification_status: str = "unverified",
    ) -> Task:
        """Create a new task with the specified dependencies.

        Creates a new task and automatically determines its initial status.
        If the task has dependencies that are not completed, it will be
        created with BLOCKED status. Otherwise, it will be PENDING.

        Args:
            subject: Short title or summary of the task.
            description: Detailed description of what needs to be done.
            blocked_by: List of task IDs that must be completed before
                        this task can start. Defaults to empty list.
            owner: The person or entity responsible for the task.
                   Defaults to empty string.
            metadata: Additional key-value data associated with the task.
                      Defaults to empty dict.
            goal_anchor_id: Optional ID of the goal anchor this task relates to.
            checkpoint_ids: List of checkpoint IDs associated with this task.
            verification_status: Initial verification status. Defaults to "unverified".

        Returns:
            The newly created Task instance.

        Raises:
            CycleDetectedError: If adding the dependencies would create a cycle.
            TaskNotFoundError: If any dependency task doesn't exist.
        """
        with self.lock:
            task_id = f"task_{len(self.tasks) + 1:04d}"
            blocked_by = blocked_by or []

            # Validate that all dependencies exist
            self._validate_dependencies(blocked_by)

            # Check for cycles
            if self._detect_cycle(task_id, blocked_by):
                raise CycleDetectedError(
                    f"Adding dependencies {blocked_by} to task {task_id} "
                    "would create a dependency cycle"
                )

            task = Task(
                id=task_id,
                subject=subject,
                description=description,
                status=TaskStatus.PENDING,
                blocks=[],
                blocked_by=blocked_by,
                owner=owner,
                metadata=metadata or {},
                goal_anchor_id=goal_anchor_id,
                checkpoint_ids=checkpoint_ids or [],
                verification_status=verification_status,
            )

            # Update dependency relationships
            for dep_id in blocked_by:
                if task_id not in self.tasks[dep_id].blocks:
                    self.tasks[dep_id].blocks.append(task_id)

            # Set initial status based on dependencies
            if blocked_by:
                deps_completed = all(
                    self.tasks[dep_id].status == TaskStatus.COMPLETED
                    for dep_id in blocked_by
                )
                if not deps_completed:
                    task.status = TaskStatus.BLOCKED

            self.tasks[task_id] = task
            self._save()
            return task

    def complete_task(self, task_id: str) -> Task:
        """Mark a task as completed and update dependent tasks.

        Marks the specified task as completed and automatically updates
        the status of any tasks that were blocked by this task. If all
        dependencies of a blocked task are now completed, that task
        will be unblocked and set to PENDING status.

        Args:
            task_id: The ID of the task to complete.

        Returns:
            The updated Task instance.

        Raises:
            TaskNotFoundError: If the task doesn't exist.
        """
        with self.lock:
            if task_id not in self.tasks:
                raise TaskNotFoundError(f"Task '{task_id}' not found")

            task = self.tasks[task_id]
            task.status = TaskStatus.COMPLETED

            # Update dependencies and unlock tasks whose deps are all completed
            self._update_dependencies()

            self._save()
            return task

    def _update_dependencies(self) -> None:
        """Update status of tasks based on completed dependencies.

        Iterates through all blocked tasks and checks if all their
        dependencies have been completed. If so, changes their status
        from BLOCKED to PENDING, effectively unlocking them.

        This method is called automatically after completing a task.
        Must be called while holding the lock.
        """
        for task in self.tasks.values():
            if task.status == TaskStatus.BLOCKED:
                if task.blocked_by:
                    all_completed = all(
                        self.tasks[dep_id].status == TaskStatus.COMPLETED
                        for dep_id in task.blocked_by
                    )
                    if all_completed:
                        task.status = TaskStatus.PENDING

    def list_tasks(self, status: Optional[TaskStatus] = None) -> List[Task]:
        """List tasks, optionally filtered by status.

        Returns a list of tasks matching the specified status.
        If no status is specified, returns all tasks.

        Args:
            status: Optional TaskStatus to filter by. If None, returns
                    all tasks regardless of status.

        Returns:
            List of Task instances matching the filter criteria.
        """
        with self.lock:
            if status is None:
                return list(self.tasks.values())
            return [
                task for task in self.tasks.values() if task.status == status
            ]

    def get_task(self, task_id: str) -> Task:
        """Get a specific task by ID.

        Args:
            task_id: The ID of the task to retrieve.

        Returns:
            The Task instance.

        Raises:
            TaskNotFoundError: If the task doesn't exist.
        """
        with self.lock:
            if task_id not in self.tasks:
                raise TaskNotFoundError(f"Task '{task_id}' not found")
            return self.tasks[task_id]

    def delete_task(self, task_id: str) -> None:
        """Delete a task and update related dependencies.

        Removes the task from the store and updates the dependency
        lists of any tasks that depended on this task or were blocked
        by it.

        Args:
            task_id: The ID of the task to delete.

        Raises:
            TaskNotFoundError: If the task doesn't exist.
        """
        with self.lock:
            if task_id not in self.tasks:
                raise TaskNotFoundError(f"Task '{task_id}' not found")

            task = self.tasks[task_id]

            # Remove this task from other tasks' dependency lists
            for dep_id in task.blocked_by:
                if dep_id in self.tasks and task_id in self.tasks[dep_id].blocks:
                    self.tasks[dep_id].blocks.remove(task_id)

            for blocked_id in task.blocks:
                if blocked_id in self.tasks and task_id in self.tasks[blocked_id].blocked_by:
                    self.tasks[blocked_id].blocked_by.remove(task_id)

            del self.tasks[task_id]
            self._save()

    def set_task_active(self, task_id: str) -> Task:
        """Set a task's status to active.

        Args:
            task_id: The ID of the task to set as active.

        Returns:
            The updated Task instance.

        Raises:
            TaskNotFoundError: If the task doesn't exist.
        """
        with self.lock:
            if task_id not in self.tasks:
                raise TaskNotFoundError(f"Task '{task_id}' not found")

            task = self.tasks[task_id]
            task.status = TaskStatus.ACTIVE
            self._save()
            return task

    def set_verification_status(
        self,
        task_id: str,
        status: str,
        checkpoint_ids: Optional[List[str]] = None,
    ) -> Task:
        """Set a task's verification status and optionally add checkpoints.

        Args:
            task_id: The ID of the task to update.
            status: New verification status ("unverified" | "verified" | "flagged").
            checkpoint_ids: Optional list of checkpoint IDs to associate.

        Returns:
            The updated Task instance.

        Raises:
            TaskNotFoundError: If the task doesn't exist.
            ValueError: If status is not valid.
        """
        valid_statuses = {"unverified", "verified", "flagged"}
        if status not in valid_statuses:
            raise ValueError(f"Invalid verification status. Must be one of: {valid_statuses}")

        with self.lock:
            if task_id not in self.tasks:
                raise TaskNotFoundError(f"Task '{task_id}' not found")

            task = self.tasks[task_id]
            task.verification_status = status

            if checkpoint_ids:
                for cp_id in checkpoint_ids:
                    if cp_id not in task.checkpoint_ids:
                        task.checkpoint_ids.append(cp_id)

            self._save()
            return task

    def flag_task(
        self,
        task_id: str,
        reason: str,
        checkpoint_id: Optional[str] = None,
    ) -> Task:
        """Flag a task for review due to potential issues.

        Args:
            task_id: The ID of the task to flag.
            reason: Reason for flagging (stored in metadata).
            checkpoint_id: Optional checkpoint ID that triggered the flag.

        Returns:
            The updated Task instance.

        Raises:
            TaskNotFoundError: If the task doesn't exist.
        """
        with self.lock:
            if task_id not in self.tasks:
                raise TaskNotFoundError(f"Task '{task_id}' not found")

            task = self.tasks[task_id]
            task.verification_status = "flagged"
            task.metadata["flagged_reason"] = reason

            if checkpoint_id and checkpoint_id not in task.checkpoint_ids:
                task.checkpoint_ids.append(checkpoint_id)

            self._save()
            return task
