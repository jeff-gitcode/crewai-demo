from concurrent.futures import ThreadPoolExecutor

from app.store import TodoStore


def test_concurrent_creates_have_unique_ids():
    store = TodoStore()
    with ThreadPoolExecutor(max_workers=16) as executor:
        todos = list(
            executor.map(lambda n: store.create(f"Todo {n}", False), range(100))
        )
    assert len({todo.id for todo in todos}) == 100
    assert len(store.list()) == 100


def test_concurrent_updates_preserve_other_fields():
    store = TodoStore()
    todo = store.create("Original", False)
    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(
            executor.map(
                lambda changes: store.update(todo.id, changes),
                [{"title": "Updated"}, {"completed": True}],
            )
        )
    assert all(result is not None for result in results)
    assert store.get(todo.id).model_dump() == {
        "id": todo.id,
        "title": "Updated",
        "completed": True,
    }
