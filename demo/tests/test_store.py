from concurrent.futures import ThreadPoolExecutor

from app.models import TodoCreate, TodoUpdate
from app.store import TodoStore


def test_create_get_list_and_update():
    store = TodoStore()
    created = store.create(TodoCreate(title="First"))

    assert created.id == 1
    assert store.get(created.id) == created
    assert store.list() == [created]

    updated = store.update(created.id, TodoUpdate(title="Second", completed=True))

    assert updated is not None
    assert updated.title == "Second"
    assert updated.completed is True
    assert store.get(created.id) == updated


def test_update_and_delete_missing_return_none_or_false():
    store = TodoStore()

    assert store.update(999, TodoUpdate(title="Missing")) is None
    assert store.delete(999) is False


def test_delete_removes_todo():
    store = TodoStore()
    created = store.create(TodoCreate(title="Delete me"))

    assert store.delete(created.id) is True
    assert store.get(created.id) is None
    assert store.list() == []


def test_reset_clears_store_and_restarts_ids():
    store = TodoStore()
    store.create(TodoCreate(title="First"))
    store.create(TodoCreate(title="Second"))

    store.reset()

    assert store.list() == []
    assert store.create(TodoCreate(title="Fresh")).id == 1


def test_concurrent_creates_get_unique_ids():
    store = TodoStore()

    def create(index: int):
        return store.create(TodoCreate(title=f"Todo {index}")).id

    with ThreadPoolExecutor(max_workers=8) as pool:
        ids = list(pool.map(create, range(40)))

    assert sorted(ids) == list(range(1, 41))
    assert len(store.list()) == 40
