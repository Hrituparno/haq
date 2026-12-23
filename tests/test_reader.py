from datetime import date

import pytest

from haq.models import Kind
from haq.reader import amounts, dates, read

NOW = date(2026, 12, 23)


def test_failed_transfer():
    r = read("Rs.2,000.00 debited from A/c XX1234 on 18-12-26 to Rahul Sharma via UPI but txn failed. "
             "UPI Ref 635212345678. Avl Bal Rs 14,250.10", NOW)
    assert (r.kind, r.amount_paise, r.event_date, r.party, r.reference) == (
        Kind.UPI_TRANSFER, 2000_00, date(2026, 12, 18), "Rahul Sharma", "635212345678")


def test_balance_is_never_the_amount():
    assert amounts("Avl Bal: Rs 14,250.10. Debited INR 500") == [500_00]


def test_successful_debit_is_not_a_claim():
    assert read("Rs 500 debited from A/c XX1234 to Rahul via UPI on 18-12-26. Ref 635212345678", NOW).kind \
        is Kind.NOT_A_CLAIM


def test_failure_without_debit_is_not_a_claim():
    assert read("UPI payment of Rs 500 to Rahul failed. No amount has been debited.", NOW).kind is Kind.NOT_A_CLAIM


def test_unknown_payee_is_left_unknown():
    assert read("Rs 750 debited via UPI but transaction failed on 20/12/2026", NOW).kind is Kind.UPI_UNKNOWN


def test_shopping_refund_uses_the_longest_promise():
    r = read("Flipkart: refund of ₹1,499 for order OD4321987650 initiated on 10 Dec. "
             "It will be credited within 5-7 business days.", NOW)
    assert (r.kind, r.promised_days, r.promised_working_days, r.event_date) == (
        Kind.SHOPPING_REFUND, 7, True, date(2026, 12, 10))


def test_money_back():
    assert read("Rs 2000 credited to your A/c XX1234 on 22-12-26 towards UPI reversal.", NOW).kind is Kind.MONEY_BACK


@pytest.mark.parametrize("text", ["18-12-26", "18/12/2026", "18Dec26", "18 December", "Dec 18", "2026-12-18"])
def test_date_formats(text):
    assert dates(text, NOW) == [(date(2026, 12, 18), False)]


def test_date_without_year_does_not_land_in_the_future():
    assert dates("30 Dec", date(2027, 1, 4)) == [(date(2026, 12, 30), False)]


def test_impossible_date_is_ignored():
    assert dates("31-02-26", NOW) == []
