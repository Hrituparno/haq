from datetime import date

import pytest

from haq.agent import Agent, State
from haq.cases import Status, answer, mark, open_case, owed, status
from haq.letters import letter

DAY = date(2026, 12, 18)


def make(text, today=DAY):
    return open_case("w", Agent().run(State(text=text, received=today, today=today)))


UPI = "Rs 2000 debited on 18-12-26 to Rahul via UPI but failed. Ref 635212345678"
SHOP = "Myntra: refund of Rs 899 for order 12345678 initiated on 18 Dec, will be credited within 5 days"


def test_full_life_of_a_failed_transfer():
    c = make(UPI)
    assert status(c, date(2026, 12, 19)) is Status.WAITING
    assert letter(c, date(2026, 12, 19)) is None
    late = date(2026, 12, 23)
    assert status(c, late) is Status.OVERDUE and owed(c, late) == 400_00
    body = letter(c, late)["body"]
    assert all(x in body for x in ("₹2,000", "₹400", "19 Dec 2026", "635212345678", "Rahul", "4 days late"))
    mark(c, "complained", late, late)
    assert status(c, date(2027, 1, 22)) is Status.COMPLAINED
    assert status(c, date(2027, 1, 23)) is Status.ESCALATE
    assert "Ombudsman" in letter(c, date(2027, 1, 23))["to"]


def test_late_refund_keeps_compensation_open_and_stops_the_clock():
    c = make(UPI)
    today = date(2026, 12, 30)
    mark(c, "refunded", date(2026, 12, 22), today)
    assert status(c, today) is Status.COMPENSATION
    assert owed(c, today) == owed(c, date(2027, 3, 1)) == 300_00
    assert "₹300" in letter(c, today)["body"]
    mark(c, "compensated", today, today)
    assert status(c, today) is Status.CLOSED


def test_refund_on_time_closes_the_case():
    c = make(UPI)
    mark(c, "refunded", date(2026, 12, 19), date(2026, 12, 19))
    assert status(c, date(2027, 1, 1)) is Status.CLOSED


def test_late_shop_refund_closes_without_a_fixed_amount():
    c = make(SHOP)
    today = date(2027, 1, 5)
    assert status(c, today) is Status.OVERDUE and "₹100" not in letter(c, today)["body"]
    mark(c, "refunded", today, today)
    assert status(c, today) is Status.CLOSED


def test_answering_the_payee_question_sets_the_right_deadline():
    c = make("Rs 750 debited via UPI but transaction failed on 18/12/2026")
    assert status(c, DAY) is Status.NEEDS_INFO
    answer(c, "shop", DAY)
    assert c.due == date(2026, 12, 23) and status(c, DAY) is Status.WAITING


def test_two_questions_in_a_row():
    c = make("Your return is picked up. Refund for order 88776655 is initiated.")
    assert c.question == "amount"
    answer(c, "1,499", DAY)
    assert c.question == "promise"
    answer(c, "none", DAY)
    assert status(c, DAY) is Status.NO_DATE and letter(c, DAY)


@pytest.mark.parametrize("bad", ["", "abc", "-5", "nan", "inf", "1e99"])
def test_bad_amounts_are_refused(bad):
    c = make("Your return is picked up. Refund for order 88776655 is initiated.")
    with pytest.raises(ValueError):
        answer(c, bad, DAY)


def test_marks_must_fit_the_case():
    c = make(UPI)
    with pytest.raises(ValueError):
        mark(c, "complained", DAY, DAY)
    with pytest.raises(ValueError):
        mark(c, "refunded", date(2027, 1, 1), DAY)
    with pytest.raises(ValueError):
        mark(c, "refunded", date(2026, 12, 1), DAY)
