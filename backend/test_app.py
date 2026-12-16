import app as a
import pytest

GOOD = dict(name="Ann", course="Mech", supervisor="Bob", tools=["hammer"])
AUTH = {"X-Auth": "pw"}


@pytest.fixture
def c(tmp_path, monkeypatch):
    monkeypatch.setattr(a, "PASSWORD", "pw")
    monkeypatch.setattr(a, "DATA_FILE", str(tmp_path / "r.json"))
    monkeypatch.setattr(a, "db", {})
    return a.app.test_client()


def test_full_flow(c):
    rid = c.post("/submit_request", json=GOOD).json["id"]
    assert c.get("/check_status/" + rid).json["status"] == "pending"
    assert c.get("/get_requests", headers=AUTH).json[0]["id"] == rid
    c.post("/update_status", json=dict(id=rid, status="ready"), headers=AUTH)
    assert c.get("/check_status/" + rid).json["status"] == "ready"
    c.post("/update_status", json=dict(id=rid, status="fulfilled"), headers=AUTH)
    assert c.get("/check_status/" + rid).status_code == 404
    # second Clear on the same id is a clean 404, not a crash
    r = c.post("/update_status", json=dict(id=rid, status="fulfilled"), headers=AUTH)
    assert r.status_code == 404


def test_auth_required(c):
    assert c.get("/get_requests").status_code == 401
    assert c.get("/get_requests", headers={"X-Auth": "no"}).status_code == 401
    assert c.post("/update_status", json=dict(id="x", status="ready")).status_code == 401


@pytest.mark.parametrize("bad", [
    {}, dict(GOOD, tools="hammer"), dict(GOOD, tools=[]), dict(GOOD, name=""),
    dict(GOOD, name="x" * 101), dict(GOOD, tools=[1]), dict(GOOD, course=None),
])
def test_bad_payload(c, bad):
    assert c.post("/submit_request", json=bad).status_code == 400


def test_survives_restart(c):
    rid = c.post("/submit_request", json=GOOD).json["id"]
    assert rid in a.load()
