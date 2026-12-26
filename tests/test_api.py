import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from haq.api import app

from .conftest import DAY

UPI = f"Rs 2000 debited on {DAY} to Rahul via UPI but failed. Ref 635212345678"


@pytest.fixture
def web():
    return TestClient(app, headers={"X-Workspace": str(uuid.uuid4())})


def test_case_moves_with_the_clock(web):
    case = web.post("/api/messages", json={"text": UPI}).json()["case"]
    assert case["status"] == "waiting"
    later = web.post("/api/clock", json={"days": 5}).json()["cases"][0]
    assert (later["status"], later["compensation"], later["days_late"]) == ("overdue", "₹400", 4)
    assert later["letter"]["to"] == "Your bank or UPI app"
    assert len(web.get("/api/cases").json()["cases"][0]["events"]) == 3  # reading twice adds nothing


def test_workspaces_cannot_see_each_other(web):
    case = web.post("/api/messages", json={"text": UPI}).json()["case"]
    other = {"X-Workspace": str(uuid.uuid4())}
    assert web.get("/api/cases", headers=other).json()["cases"] == []
    assert web.delete(f"/api/cases/{case['id']}", headers=other).status_code == 404
    assert web.post(f"/api/cases/{case['id']}/mark", json={"what": "refunded"}, headers=other).status_code == 404
    assert web.get(f"/api/cases/{case['id']}/reminder.ics", headers=other).status_code == 404


def test_key_is_required():
    assert TestClient(app).get("/api/cases").status_code == 400


def test_scam_saves_nothing(web):
    out = web.post("/api/messages", json={"text": "Enter your UPI PIN to get refund of Rs 500"}).json()
    assert out["outcome"] == "scam" and out["reasons"] and web.get("/api/cases").json()["cases"] == []


def test_same_message_twice_is_one_case(web):
    web.post("/api/messages", json={"text": UPI})
    assert web.post("/api/messages", json={"text": UPI}).json()["duplicate"]
    assert len(web.get("/api/cases").json()["cases"]) == 1


def test_money_back_points_to_the_case_but_does_not_close_it(web):
    case = web.post("/api/messages", json={"text": UPI}).json()["case"]
    out = web.post("/api/messages", json={"text": "Rs 2000 credited to your A/c towards UPI reversal"}).json()
    assert out["match"]["id"] == case["id"] and out["match"]["status"] == "waiting"


def test_reminder(web):
    case = web.post("/api/messages", json={"text": UPI}).json()["case"]
    body = web.get(f"/api/cases/{case['id']}/reminder.ics").text
    due = date.fromisoformat(case["due"]) + timedelta(days=1)
    assert f"DTSTART;VALUE=DATE:{due:%Y%m%d}" in body and "₹2\\,000" in body


def test_delete_everything(web):
    web.post("/api/messages", json={"text": UPI})
    assert web.delete("/api/workspace").json() == {"ok": True}
    assert web.get("/api/cases").json()["cases"] == []


def test_manual_case_uses_the_same_rules(web):
    day = web.get("/api/cases").json()["today"]
    body = {"kind": "upi_merchant", "amount_rupees": 640.5, "event_date": day, "party": "Tea stall"}
    c = web.post("/api/cases", json=body).json()
    assert c["amount"] == "₹640.50" and (date.fromisoformat(c["due"]) - date.fromisoformat(day)).days == 5
    assert web.post("/api/cases", json=body | {"event_date": "2099-01-01"}).status_code == 422
    assert web.post("/api/cases", json=body | {"amount_rupees": 0}).status_code == 422


def test_unclear_payee_is_asked_and_answered(web):
    text = f"INR 750.00 debited from A/c XX1234 on {DAY} by UPI. Transaction declined. Ref 635600001111"
    c = web.post("/api/messages", json={"text": text}).json()["case"]
    assert (c["status"], c["question"], c["letter"], c["due"]) == ("needs_info", "payee", None, None)
    assert web.post(f"/api/cases/{c['id']}/answer", json={"value": "alien"}).status_code == 422
    assert web.post(f"/api/cases/{c['id']}/answer", json={"value": "shop"}).json()["status"] == "waiting"


def test_user_can_correct_a_misread_case(web):
    c = web.post("/api/messages", json={"text": UPI}).json()["case"]
    web.post("/api/clock", json={"days": 10})
    body = {"kind": "upi_merchant", "amount_rupees": 250, "event_date": c["event_date"], "party": "Tea stall", "reference": ""}
    fixed = web.put(f"/api/cases/{c['id']}", json=body).json()
    assert (fixed["amount"], fixed["party"], fixed["reference"], fixed["days_late"]) == ("₹250", "Tea stall", None, 5)
    assert fixed["compensation"] == "₹500" and "Tea stall" in fixed["letter"]["body"]
    web.post(f"/api/cases/{c['id']}/mark", json={"what": "complained", "on": fixed["due"]})
    assert web.put(f"/api/cases/{c['id']}", json=body | {"event_date": web.get("/api/cases").json()["today"]}).status_code == 422
    assert web.put(f"/api/cases/{c['id']}", json=body, headers={"X-Workspace": str(uuid.uuid4())}).status_code == 404


def test_correcting_settles_an_open_question(web):
    text = f"INR 750.00 debited from A/c XX1234 on {DAY} by UPI. Transaction declined. Ref 635600001111"
    c = web.post("/api/messages", json={"text": text}).json()["case"]
    body = {"kind": "upi_transfer", "amount_rupees": 750, "event_date": c["event_date"]}
    assert web.put(f"/api/cases/{c['id']}", json=body).json()["status"] == "waiting"
