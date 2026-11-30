from fastapi.testclient import TestClient

from app.main import create_app


def client() -> TestClient:
    return TestClient(create_app())


def test_note_crud_round_trip():
    api = client()

    created = api.post("/notes", json={"title": "Groceries", "content": "milk"})
    assert created.status_code == 201
    note_id = created.json()["id"]

    assert api.get(f"/notes/{note_id}").json()["title"] == "Groceries"

    patched = api.patch(f"/notes/{note_id}", json={"content": "oat milk"})
    assert patched.status_code == 200
    assert patched.json()["content"] == "oat milk"
    assert patched.json()["title"] == "Groceries"

    assert api.delete(f"/notes/{note_id}").status_code == 204
    assert api.get(f"/notes/{note_id}").status_code == 404


def test_note_validation_and_missing_ids():
    api = client()

    assert api.post("/notes", json={"title": "   "}).status_code == 422
    assert api.post("/notes", json={"title": "x", "extra": 1}).status_code == 422
    assert api.get("/notes/0").status_code == 422
    assert api.get("/notes/999").json() == {"detail": "note not found"}
    assert api.patch("/notes/999", json={"title": "y"}).status_code == 404
    assert api.delete("/notes/999").status_code == 404


def test_note_list_pagination():
    api = client()
    for index in range(3):
        api.post("/notes", json={"title": f"note {index}"})

    page = api.get("/notes", params={"limit": 2, "offset": 1}).json()
    assert [note["title"] for note in page] == ["note 1", "note 2"]
    assert api.get("/notes", params={"limit": 0}).status_code == 422
