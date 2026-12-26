import uuid
from datetime import date

import pytest
from fastapi.testclient import TestClient

from haq.api import app
from haq.insights import window

from .conftest import DAY


@pytest.fixture
def web():
    return TestClient(app, headers={"X-Workspace": str(uuid.uuid4())})


def test_window_crosses_the_year():
    assert window(date(2027, 1, 15), 3) == [date(2026, 11, 1), date(2026, 12, 1), date(2027, 1, 1)]


def test_empty(web):
    i = web.get("/api/insights").json()
    assert (i["cases"], i["back"], i["days_to_return"], i["notes"], i["agent"]["messages"]) == (0, 0, None, [], 0)
    assert len(i["by_month"]) == 6


def test_totals_agree_with_the_cases(web):
    web.post("/api/sample")
    cs = web.get("/api/cases").json()["cases"]
    i = web.get("/api/insights?months=12").json()
    assert len(cs) == i["cases"] == 17
    assert i["back"] == sum(c["amount_paise"] for c in cs if c["refunded_on"])
    assert i["out"] == sum(c["amount_paise"] for c in cs if not c["refunded_on"]) == sum(s["amount"] for s in i["stages"])
    assert sum(m["back"] + m["out"] for m in i["by_month"]) == i["back"] + i["out"]
    assert i["agent"]["messages"] == 20 == sum(o["count"] for o in i["agent"]["outcomes"])
    owed = sum(c["compensation_paise"] for c in cs)
    assert i["compensation_possible"] + i["compensation_received"] == owed and i["compensation_received"] == 1100_00
    assert i["waits"][0]["name"] == "Ajio" and any("Ajio" in n for n in i["notes"])


def test_shorter_period_shows_less(web):
    web.post("/api/sample")
    assert web.get("/api/insights?months=3").json()["cases"] < web.get("/api/insights?months=12").json()["cases"]
    assert web.get("/api/insights?months=99").status_code == 422


def test_sample_loads_once_and_leaves_real_cases_alone(web):
    web.post("/api/messages", json={"text": f"Rs 2000 debited on {DAY} to Rahul via UPI but failed."})
    web.post("/api/sample")
    web.post("/api/sample")
    assert len(web.get("/api/cases").json()["cases"]) == 18
    web.delete("/api/sample")
    assert [c["sample"] for c in web.get("/api/cases").json()["cases"]] == [False]
    i = web.get("/api/insights").json()
    assert (i["has_sample"], i["agent"]["messages"]) == (False, 1)


def test_ending_the_demo_restores_today_and_keeps_real_cases(web):
    web.post("/api/messages", json={"text": f"Rs 2000 debited on {DAY} to Rahul via UPI but failed."})
    web.post("/api/messages", json={"text": f"Rs 75 debited on {DAY} to Asha via UPI but failed.", "example": True})
    web.post("/api/sample")
    web.post("/api/clock", json={"days": 30})
    web.delete("/api/sample")
    now = web.get("/api/cases").json()
    assert (now["days_ahead"], [(c["amount"], c["status"]) for c in now["cases"]]) == (0, [("₹2,000", "waiting")])


def test_saved_scores_sit_side_by_side():
    from evals.run import merge
    a = merge({}, {"reader": "qwen3:8b", "n": 1})
    b = merge(merge(a, {"reader": "built-in reader", "n": 2}), {"reader": "qwen3:8b", "n": 3})
    assert [(r["reader"], r["n"]) for r in b["readers"]] == [("built-in reader", 2), ("qwen3:8b", 3)]
