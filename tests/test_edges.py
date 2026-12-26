"""Awkward messages, and what happens after a payment is saved."""

import uuid
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text

from evals.edges import got, right, rows
from haq import reports, rules
from haq.agent import Agent
from haq.api import Sessions, app
from haq.db import Case, Report, make_sessions
from haq.models import Kind

TODAY = datetime.now(ZoneInfo("Asia/Kolkata")).date()


def ago(n: int) -> str:
    return (TODAY - timedelta(days=n)).strftime("%d-%m-%Y")


@pytest.fixture
def web():
    with TestClient(app, headers={"X-Workspace": str(uuid.uuid4())}) as c:
        yield c


def send(web, message, **answers):
    r = web.post("/api/messages", json={"text": message, "answers": answers})
    assert r.status_code == 200, r.text
    return r.json()


def mark(web, case, what, n=0, amount=None):
    return web.post(f"/api/cases/{case['id']}/mark", json={
        "what": what, "on": (TODAY - timedelta(days=n)).isoformat(), "amount_rupees": amount})


@pytest.mark.parametrize("row", rows("edge_known"), ids=lambda r: r["text"][:40])
def test_known_edge_cases(row):
    assert right(row, got(Agent(), row["text"], date.fromisoformat(row["received"])))


UPI = f"Rs 2,000 debited on {ago(10)} to Rahul Sharma via UPI but failed. Ref 635212345678"
SHOP = f"Myntra: refund of Rs 1,499 for order 1122334455 initiated on {ago(12)}. It will reach you in 5 days."


def test_questions_save_nothing_until_answered(web):
    message = f"UPI payment of Rs 700 to Ravi failed on {ago(3)}."
    assert send(web, message)["ask"] == "debited"
    assert send(web, message, debited="unsure")["advice"]["title"] == "Check your bank statement first"
    assert web.get("/api/cases").json()["cases"] == []
    case = send(web, message, debited="yes")["case"]
    assert (case["kind"], case["amount"], case["days_late"]) == ("upi_transfer", "₹700", 2)


def test_someone_elses_payment(web):
    message = f"My friend's UPI payment of Rs 3,000 to Sana failed and money was debited on {ago(4)}."
    assert send(web, message)["ask"] == "whose"
    assert send(web, message, whose="theirs")["outcome"] == "help"
    assert send(web, message, whose="mine")["case"]["amount"] == "₹3,000"


def test_impossible_date_is_asked(web):
    message = "UPI payment of Rs 800 to Arun failed on 31-11-2026, money debited."
    assert send(web, message)["ask"] == "paid_on"
    day = (TODAY - timedelta(days=5)).isoformat()
    assert send(web, message, paid_on=day)["case"]["event_date"] == day
    late = web.post("/api/messages", json={"text": message, "answers": {"paid_on": (TODAY + timedelta(days=1)).isoformat()}})
    assert late.status_code == 422


def test_several_payments_in_one_message(web):
    message = "\n".join(f"Rs {a} debited on {ago(6)} to {n} via UPI failed." for a, n in (("500", "Asha Rao"), ("900", "Vikram Jain"),
                                                                                       ("1,200", "Neha Das")))
    first = send(web, message)
    assert first["ask"] == "which" and [o["amount"] for o in first["options"]] == ["₹500", "₹900", "₹1,200"]
    done = send(web, message, which=[0, 2])
    assert done["outcome"] == "several" and [c["party"] for c in done["cases"]] == ["Asha Rao", "Neha Das"]
    assert web.post("/api/messages", json={"text": message, "answers": {"which": [9]}}).status_code == 422


def test_charged_twice_tracks_the_extra_one(web):
    message = f"Paid Rs 640 to Sharma Medical Store by UPI on {ago(8)} but money got cut twice. Ref 635211112222 and 635211113333"
    first = send(web, message)
    assert first["ask"] == "twice" and first["options"] == ["635211112222", "635211113333"]
    case = send(web, message, twice="635211113333")["case"]
    assert (case["reference"], case["kind"]) == ("635211113333", "upi_merchant")


@pytest.mark.parametrize(("message", "answers", "words"), [
    ("Ajio: Refund of Rs 1,650 for order 44556677 has been added to your AJIO Wallet.", {"store_credit": "no"}, "store credit"),
    ("Amazon: Your refund request for order 11223344 of Rs 2,300 has been rejected.", {"rejected": "yes"}, "rejected my refund"),
])
def test_shop_said_no(web, message, answers, words):
    case = send(web, message, **answers)["case"]
    assert case["status"] == "no_date" and words in case["letter"]["body"]


def test_part_refund_keeps_the_rest_open(web):
    case = send(web, SHOP)["case"]
    news = send(web, "Myntra: Refund of Rs 1,200 for order 1122334455 has been credited to your account.")
    assert news["match"]["id"] == case["id"] and news["partial"] and news["arrived_paise"] == 1200_00
    after = mark(web, case, "partial", amount=1200).json()
    assert (after["left_paise"], after["status"]) == (299_00, "overdue")
    assert "Still due: ₹299" in after["letter"]["body"] and "Only part" in after["letter"]["body"]
    assert mark(web, case, "partial", amount=299).status_code == 422  # that would be all of it
    rest = send(web, "Myntra: Refund of Rs 299 for order 1122334455 has been credited to your account.")
    assert rest["match"]["id"] == case["id"] and not rest["partial"]
    n = web.get("/api/insights").json()
    assert (n["back"], n["out"]) == (1200_00, 299_00)


def test_settling_for_less_closes_the_case(web):
    case = send(web, SHOP)["case"]
    done = mark(web, case, "settled", amount=1200).json()
    assert (done["status"], done["back_paise"], done["left_paise"]) == ("closed", 1200_00, 0)


def test_a_shop_refund_never_settles_another_payment(web):
    send(web, f"Rs 1,200 debited on {ago(9)} to Neha Das via UPI but failed.")
    shop = send(web, SHOP)["case"]
    news = send(web, "Myntra: Refund of Rs 1,200 for order 1122334455 has been credited to your account.")
    assert news["match"]["id"] == shop["id"] and news["partial"]
    assert send(web, "Ajio: Refund of Rs 1,200 has been credited to your account.")["match"] is None


def test_a_year_before_the_amount_is_not_the_amount():
    for t in ("At the PNB ATM on 03-12-2026, Rs 4,500 was debited but no cash was given.", "ATM on 03-12-2026 Rs 4,500 debited, no cash given."):
        assert got(Agent(), t)["amount"] == 4500


def test_a_promised_date_is_not_an_unusable_one():
    g = got(Agent(), "Croma: You paid Rs 7,000. Refund amount Rs 900 for order 445566 will be credited by 30-12-2026.")
    assert (g["outcome"], g["amount"], g["due"]) == ("case", 900, date(2026, 12, 30))


def test_credited_back_is_money_back():
    assert got(Agent(), "Rs 310 for your failed UPI payment has been credited back to your account.")["outcome"] == "money_back"


def test_part_refund_never_matches_a_different_order(web):
    send(web, SHOP)
    news = send(web, "Myntra: Refund of Rs 300 for order 9988776655 has been credited to your account.")
    assert news["match"] is None


def test_refusal_opens_the_next_step_at_once(web):
    case = send(web, UPI)["case"]
    mark(web, case, "complained", 5)
    assert mark(web, case, "escalated").status_code == 422
    assert mark(web, case, "refused", 6).status_code == 422  # before the complaint
    after = mark(web, case, "refused", 1).json()
    assert after["status"] == "escalate" and "They refused it on" in after["letter"]["body"]
    assert after["escalate_by"] == (TODAY + timedelta(days=89)).isoformat()
    assert mark(web, case, "escalated").json()["status"] == "escalated"


def test_undo_steps_back_one_at_a_time(web):
    case = send(web, UPI)["case"]
    mark(web, case, "complained", 3)
    mark(web, case, "refunded")
    back = web.post(f"/api/cases/{case['id']}/undo").json()
    assert (back["status"], back["refunded_on"], back["undo"]) == ("complained", None, "complaint sent")
    assert web.post(f"/api/cases/{case['id']}/undo").json()["status"] == "overdue"
    assert web.post(f"/api/cases/{case['id']}/undo").status_code == 422


def test_undo_a_part_refund(web):
    case = send(web, SHOP)["case"]
    mark(web, case, "partial", amount=500)
    assert web.post(f"/api/cases/{case['id']}/undo").json()["left_paise"] == 1499_00


def test_same_payment_in_other_words_is_asked(web):
    case = send(web, UPI)["case"]
    again = f"I sent Rahul Rs 2,000 by UPI on {ago(10)}, it failed and money was cut"
    first = send(web, again)
    assert first["ask"] == "same" and first["match"]["id"] == case["id"]
    assert send(web, again, same="yes")["duplicate"]
    assert len(web.get("/api/cases").json()["cases"]) == 1
    assert not send(web, again, same="no")["duplicate"]


def test_two_references_are_two_payments(web):
    send(web, UPI)
    other = send(web, f"Rs 2,000 debited on {ago(10)} to Rahul Sharma via UPI but failed. Ref 635299990000")
    assert other["outcome"] == "case" and not other["duplicate"]  # its own reference: clearly another payment


def test_money_that_reached_the_person_late(web):
    case = send(web, UPI)["case"]
    done = mark(web, case, "reached", 2).json()
    assert (done["status"], done["compensation_paise"], done["left_paise"], done["letter"]) == ("closed", 0, 0, None)
    assert mark(web, send(web, SHOP)["case"], "reached").status_code == 422


def test_urgent_advice_for_a_payment_you_did_not_make(web):
    r = send(web, f"Rs 9,999 was debited from my account by UPI on {ago(1)} but I never made this payment.")
    assert r["outcome"] == "help" and r["advice"]["urgent"] and "1930" in " ".join(r["advice"]["steps"])
    assert web.get("/api/cases").json()["cases"] == []


def test_bank_footers_are_not_read_as_fraud():
    for footer in ("If not done by you, call 18001234567.", "Not you? Report unauthorised transactions on 18001234567."):
        g = got(Agent(), "Rs 1,200 sent to Neha Gupta via UPI on 22-12-2026. Ref 636500003333. " + footer)
        assert g["outcome"] == "not_a_claim"


@pytest.mark.parametrize(("kind", "days"), [(Kind.ATM_CASH, 5), (Kind.IMPS_TRANSFER, 1), (Kind.WALLET_PAYMENT, 1)])
def test_new_payment_rules(kind, days):
    start = date(2026, 12, 1)
    due = rules.deadline(kind, start)
    assert due == start + timedelta(days=days)
    assert rules.compensation(kind, due, due + timedelta(days=3)) == 300_00


def test_atm_letter(web):
    case = send(web, f"ATM withdrawal of Rs 5,000 on {ago(9)}: cash not dispensed but account debited. Ref 998877665544")["case"]
    assert "ATM withdrawal" in case["letter"]["body"] and "₹400" in case["letter"]["body"]


def test_national_holidays_are_skipped():
    assert rules.add_working_days(date(2027, 1, 25), 1) == date(2027, 1, 27)


def test_report_is_cleaned_and_not_linked(web):
    message = "Rs.2,000 debited from A/c XX1234 to Rahul Sharma via UPI, rahul.s@okaxis. See https://x.in/a1"
    clean = web.post("/api/reports/clean", json={"text": message}).json()["text"]
    assert not any(x in clean for x in ("Rahul", "Sharma", "1234", "2,000", "okaxis", "x.in")) and "via UPI" in clean
    # cleaned again on the way in, whatever the browser sends
    assert web.post("/api/reports", json={"text": message, "outcome": "not_a_claim", "problem": "missed"}).json() == {"ok": True}
    with Sessions() as db:
        row = db.query(Report).order_by(Report.id.desc()).first()
        assert "Rahul" not in row.text and "1234" not in row.text
        assert not hasattr(row, "workspace")


def test_names_in_lowercase_after_to_are_cleaned():
    assert "Imran" not in reports.clean("I sent Imran 500 rupees by UPI")


def test_older_database_gets_the_new_columns(tmp_path):
    url = f"sqlite:///{tmp_path / 'old.db'}"
    make_sessions(url)
    engine = create_engine(url)
    with engine.begin() as run:
        for name in ("refused_on", "reached_on", "received_paise", "reason", "steps"):
            run.execute(text(f"ALTER TABLE cases DROP COLUMN {name}"))
    with make_sessions(url)() as db:
        assert db.query(Case).count() == 0
    assert "steps" in {c["name"] for c in inspect(engine).get_columns("cases")}
