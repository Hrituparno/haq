"""One test for each problem found in the audit, so none of them can come back."""

import time
import uuid
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from haq import rules
from haq.api import Sessions, app
from haq.db import Run, Workspace
from haq.guard import Limiter
from haq.reader import read
from haq.safety import check

from .conftest import DAY

UPI = f"Rs 2000 debited on {DAY} to Rahul via UPI but failed."


@pytest.fixture
def web():
    return TestClient(app, headers={"X-Workspace": str(uuid.uuid4())})


def send(web, text, **extra):
    return web.post("/api/messages", json={"text": text, **extra})


def test_huge_amounts_are_not_stored(web):
    assert send(web, f"Rs 99,99,99,99,999 debited on {DAY} to Rahul via UPI but failed").json()["case"]["question"] == "amount"
    body = {"kind": "upi_transfer", "event_date": web.get("/api/cases").json()["today"]}
    assert web.post("/api/cases", json=body | {"amount_rupees": 9e7}).json()["amount"] == "₹9,00,00,000"
    assert web.post("/api/cases", json=body | {"amount_rupees": 9e9}).status_code == 422


def test_control_characters_are_removed(web):
    assert send(web, UPI + "\x00\x07").json()["case"]["message"] == UPI
    assert send(web, "\x00\x00\x00\x00\x00\x00").status_code == 422


def test_dates_before_the_rules_are_refused(web):
    assert send(web, "Rs 500 debited on 01-01-2015 to Rahul via UPI but failed").json()["outcome"] == "not_a_claim"
    assert send(web, UPI, received_on="0001-01-01").status_code == 422
    body = {"kind": "upi_transfer", "amount_rupees": 10, "event_date": "2015-01-01"}
    assert "2019" in web.post("/api/cases", json=body).json()["detail"]


def test_same_text_without_a_reference_is_one_case(web):
    send(web, UPI)
    assert send(web, UPI).json()["duplicate"]


def test_refund_goes_to_the_case_with_the_same_reference(web):
    send(web, f"Rs 500 debited on {DAY} to Rahul via UPI but failed. Ref 111122223333")
    send(web, f"Rs 500 debited on {DAY} to Amit via UPI but failed. Ref 444455556666")
    out = send(web, "Rs 500 credited to your A/c. UPI reversal Ref 444455556666").json()
    assert out["match"]["party"] == "Amit"


def test_going_back_in_time_undoes_later_steps(web):
    case = send(web, UPI).json()["case"]
    web.post("/api/clock", json={"days": 40})
    web.post(f"/api/cases/{case['id']}/mark", json={"what": "refunded"})
    send(web, "Rs 700 debited today to Asha via UPI but failed.")
    now = web.post("/api/clock", json={"days": 0}).json()
    assert [(c["id"], c["status"], c["refunded_on"]) for c in now["cases"]] == [(case["id"], "waiting", None)]
    assert all(e["on"] <= now["today"] for e in now["cases"][0]["events"])


def test_private_key_is_not_stored(web):
    web.get("/api/cases")
    with Sessions() as db:
        assert db.get(Workspace, web.headers["X-Workspace"]) is None


def test_runs_keep_no_message_text():
    assert not {"text", "message"} & set(Run.__table__.columns.keys())


def test_security_headers(web):
    h = web.get("/api/health").headers
    assert h["x-frame-options"] == "DENY" and "frame-ancestors 'none'" in h["content-security-policy"]


def test_limits(web, monkeypatch):
    lim = Limiter()
    assert [lim.allow("a", "x", 2, 60) for _ in range(3)] == [True, True, False] and lim.allow("b", "x", 2, 60)
    monkeypatch.setenv("RATE_LIMIT", "on")
    assert 429 in {web.post("/api/sample").status_code for _ in range(8)}


def test_oversized_upload_is_refused(web):
    assert web.post("/api/documents", files={"file": ("a.png", b"x" * 7_000_000)}).status_code == 413


@pytest.mark.parametrize(
    "piece", ["1", "rs ", "to A ", "Rs 1,", "a.b-", "a.b@", "Aa ", " ", "not credited ", "accept request ", "pay "])
def test_no_message_can_stall_the_reader(piece):
    text = (piece * 4000)[:3950] + " upi failed debited"
    start = time.perf_counter()
    read(text, date(2026, 12, 23))
    check(text)
    assert time.perf_counter() - start < 0.5


def test_ombudsman_window():
    day = date(2026, 1, 1)
    assert rules.escalate_by("upi_transfer", day) == day + timedelta(days=120)


def test_no_endpoint_sends_an_empty_reply():
    """The live network turned empty 204 replies into errors, though the work had been done."""
    assert not [r.path for r in app.routes if getattr(r, "status_code", None) == 204]
