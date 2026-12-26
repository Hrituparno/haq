"""Bank help lines, Hindi script, and asking when unsure. Messages here are made up in the style of real alerts."""

from datetime import date

import pytest

from evals.edges import got
from haq import hindi, reports
from haq.agent import Agent

FOOTERS = [
    "Call 18001112222 for dispute. SMS BLOCK 044 to 9200000000",
    "To dispute call 18001112222 or SMS BLOCK 044 to 9200000000.",
    "Not U?Call 18001112222/SMS BLOCK UPI to 7000000000.",
    "Block A/c? call 18001112222/SMS BLK 044 to 9800000000-Sample Bank",
    "Not you? Tap https://kotk.in/abc to report -Kotak",
    "Small txns?Use UPI Lite!-Sample Bank",
    "For dispute SMS BLOCK 044 to 1800000000 -SampleBank",
]
ALERT = "Sample Bank Acct XX044 debited for Rs 730.00 on 19-Dec-26; LEELA STORES credited. UPI:639000000001. "


def see(text):
    return got(Agent(), text)


@pytest.mark.parametrize("footer", FOOTERS)
def test_ordinary_alert_stays_quiet(footer):
    assert see(ALERT + footer)["outcome"] == "not_a_claim"


@pytest.mark.parametrize("footer", FOOTERS)
@pytest.mark.parametrize("form", ["{a}{f} but the payment failed and he did not receive it", "This failed but money was cut: {a}{f}",
                                  "{a}{f}\npaise kat gaye par unko nahi mile"])
def test_complaint_around_an_alert_is_heard(footer, form):
    g = see(form.format(a="Rs 730.00 debited from A/c XX044 on 19-12-26 to Leela Rao via UPI. Ref 639000000001. ", f=footer))
    assert g["outcome"] in ("case", "needs_info") and g["amount"] == 730


def test_a_mobile_number_in_a_dispute_line_is_still_suspicious():
    assert see("Rs 9,000 debited. To cancel call 9876501234 now and get your refund")["outcome"] == "scam"


@pytest.mark.parametrize(("text", "kind", "amount", "day"), [
    ("मैंने 18 दिसंबर को सुनील को ₹1,250 यूपीआई से भेजे, पैसे कट गए पर उसे नहीं मिले", "upi_transfer", 1250, date(2026, 12, 18)),
    ("एटीएम से ५,००० रुपये नहीं निकले, 19-12-2026 को खाते से पैसे कट गए", "atm_cash", 5000, date(2026, 12, 19)),
    ("अमेज़न ने ₹700 का रिफंड 20-12-2026 को शुरू किया है, 5 दिनों में मिलेगा", "shopping_refund", 700, date(2026, 12, 20)),
])
def test_hindi_script_is_read(text, kind, amount, day):
    g = see(text)
    assert (g["kind"], g["amount"], g["date"]) == (kind, amount, day)


@pytest.mark.parametrize("text", ["रिफंड पाने के लिए ओटीपी बताएं", "₹500 रिफंड पाने के लिए यूपीआई पिन डालें"])
def test_hindi_scams_are_stopped(text):
    assert see(text)["outcome"] == "scam"


@pytest.mark.parametrize("text", ["अपना ओटीपी किसी को न बताएं", "आपके खाते में ₹5,000 जमा हो गए हैं"])
def test_ordinary_hindi_opens_nothing(text):
    assert see(text)["outcome"] in ("not_a_claim", "money_back", "help")


def test_hindi_names_and_english_text_pass_through():
    assert "to सुनील" in hindi.to_english("मैंने सुनील को ₹100 भेजे")
    assert hindi.to_english("Rs 100 sent to Sunil") == "Rs 100 sent to Sunil"


def test_other_scripts_are_not_guessed():
    assert see("என் கணக்கிலிருந்து ₹500 எடுக்கப்பட்டது, பணம் வரவில்லை")["topic"] == "language"


def test_unsure_becomes_a_question_not_a_no():
    text = "I gave Rs 480 to the vegetable man by phone on 20 Dec, he swears nothing came, my bank took it"
    assert see(text)["outcome"] != "not_a_claim"


def test_hindi_report_keeps_no_names():
    assert "[word]" in reports.clean("राहुल शर्मा को ₹500") and "राहुल" not in reports.clean("राहुल शर्मा को ₹500")
