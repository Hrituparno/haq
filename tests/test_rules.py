from datetime import date

from haq import rules
from haq.models import Kind, Reading, rupees

D = date(2026, 12, 18)  # a Friday


def test_transfer_is_due_next_calendar_day():
    assert rules.deadline(Kind.UPI_TRANSFER, D) == date(2026, 12, 19)


def test_merchant_is_due_in_five_days():
    assert rules.deadline(Kind.UPI_MERCHANT, D) == date(2026, 12, 23)


def test_compensation_starts_the_day_after_the_deadline():
    due = rules.deadline(Kind.UPI_TRANSFER, D)
    assert rules.compensation(Kind.UPI_TRANSFER, due, due) == 0
    assert rules.compensation(Kind.UPI_TRANSFER, due, date(2026, 12, 23)) == 400_00


def test_shopping_promise_counts_working_days_and_has_no_daily_amount():
    r = Reading(kind=Kind.SHOPPING_REFUND, promised_days=7, promised_working_days=True)
    due = rules.deadline(Kind.SHOPPING_REFUND, D, r)
    assert due == date(2026, 12, 29)
    assert rules.compensation(Kind.SHOPPING_REFUND, due, date(2027, 2, 1)) == 0


def test_no_promise_means_no_deadline():
    assert rules.deadline(Kind.SHOPPING_REFUND, D, Reading(kind=Kind.SHOPPING_REFUND)) is None


def test_ombudsman_only_after_thirty_full_days():
    assert rules.can_escalate_from(Kind.UPI_TRANSFER, date(2026, 12, 1)) == date(2027, 1, 1)


def test_indian_number_format():
    assert rupees(12345650) == "₹1,23,456.50"
    assert rupees(99900) == "₹999"
