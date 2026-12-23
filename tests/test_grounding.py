from datetime import date

from haq.grounding import ground
from haq.models import Kind, Reading

NOW = date(2026, 12, 23)
TEXT = "Rs 2000 debited on 18-12-26 to Rahul via UPI but failed. Ref 635212345678. Avl Bal Rs 9000"


def test_supported_values_survive():
    r = Reading(kind=Kind.UPI_TRANSFER, amount_paise=2000_00, event_date=date(2026, 12, 18), party="Rahul",
                reference="635212345678")
    assert ground(r, TEXT, NOW) == (r, [])


def test_invented_values_are_dropped():
    r = Reading(kind=Kind.UPI_TRANSFER, amount_paise=20000_00, event_date=date(2026, 12, 1), party="Priya",
                reference="999999999999", promised_days=3)
    clean, dropped = ground(r, TEXT, NOW)
    assert dropped == ["amount", "date", "promised days", "reference", "name"]
    assert clean == Reading(kind=Kind.UPI_TRANSFER)


def test_balance_is_not_accepted_as_the_amount():
    assert ground(Reading(kind=Kind.UPI_TRANSFER, amount_paise=9000_00), TEXT, NOW)[1] == ["amount"]
