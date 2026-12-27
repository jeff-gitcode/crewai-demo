"""Thread-safe in-memory Todo storage for the demo."""

from threading import Lock

from app.models import Todo, TodoCreate, TodoUpdate


class TodoStore:
    def __init__(self) -> None:
        self._lock = Lock()
        self._todos: dict[int, Todo] = {}
        self._next_id = 1

    def reset(self) -> None:
        with self._lock:
            self._todos.clear()
            self._next_id = 1

    def list(self) -> list[Todo]:
        with self._lock:
            return [todo.model_copy() for todo in self._todos.values()]

    def get(self, todo_id: int) -> Todo | None:
        with self._lock:
            todo = self._todos.get(todo_id)
            return todo.model_copy() if todo is not None else None

    def create(self, payload: TodoCreate) -> Todo:
        with self._lock:
            todo = Todo(
                id=self._next_id,
                title=payload.title,
                completed=payload.completed,
            )
            self._todos[todo.id] = todo
            self._next_id += 1
            return todo.model_copy()

    def update(self, todo_id: int, payload: TodoUpdate) -> Todo | None:
        with self._lock:
            if todo_id not in self._todos:
                return None
            todo = Todo(
                id=todo_id,
                title=payload.title,
                completed=payload.completed,
            )
            self._todos[todo_id] = todo
            return todo.model_copy()

    def delete(self, todo_id: int) -> bool:
        with self._lock:
            return self._todos.pop(todo_id, None) is not None
