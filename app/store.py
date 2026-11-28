from threading import Lock

from app.models import Todo


class TodoStore:
    def __init__(self) -> None:
        self._lock = Lock()
        self._todos: dict[int, Todo] = {}
        self._next_id = 1

    def create(self, title: str, completed: bool) -> Todo:
        with self._lock:
            todo = Todo(id=self._next_id, title=title, completed=completed)
            self._todos[todo.id] = todo
            self._next_id += 1
            return todo

    def list(self) -> list[Todo]:
        with self._lock:
            return list(self._todos.values())

    def get(self, todo_id: int) -> Todo | None:
        with self._lock:
            return self._todos.get(todo_id)

    def update(self, todo_id: int, changes: dict) -> Todo | None:
        with self._lock:
            todo = self._todos.get(todo_id)
            if todo is None:
                return None
            updated = todo.model_copy(update=changes)
            self._todos[todo_id] = updated
            return updated

    def delete(self, todo_id: int) -> bool:
        with self._lock:
            return self._todos.pop(todo_id, None) is not None
