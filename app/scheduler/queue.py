"""Simple in-memory task queue."""

from collections import deque
from typing import List, Dict, Any

_task_queue: deque = deque()

def enqueue(task: Dict[str, Any]) -> None:
	"""Add a task to the queue."""
	_task_queue.append(task)

def dequeue() -> Dict[str, Any]:
	"""Remove and return the next task from the queue."""
	return _task_queue.popleft()

def peek() -> Dict[str, Any]:
	"""Return the next task without removing it."""
	return _task_queue[0]

def size() -> int:
	"""Return the number of tasks in the queue."""
	return len(_task_queue)

def clear() -> None:
	"""Clear all tasks from the queue."""
	_task_queue.clear()

def list_tasks() -> List[Dict[str, Any]]:
	"""Return a list of all queued tasks."""
	return list(_task_queue)