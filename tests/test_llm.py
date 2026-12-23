import json
from datetime import date

import httpx

from haq.agent import Agent, State
from haq.llm import ModelPlanner, ModelReader, Ollama
from haq.models import Kind

NOW = date(2026, 12, 23)
TEXT = "Hey the 640 rupees I sent Asha by gpay on 20 Dec never landed, my account got debited"


def fake(*answers):
    replies, seen = iter(answers), []

    def handle(request):
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"message": {"content": json.dumps(next(replies))}})

    return Ollama("", "test", client=httpx.Client(transport=httpx.MockTransport(handle), base_url="http://x")), seen


def test_model_reads_and_plans():
    reading = {"kind": "upi_transfer", "amount_rupees": 640, "event_date": "2026-12-20", "party": "Asha"}
    llm, seen = fake(reading, {"tool": "find_rule"})
    s = Agent(ModelReader(llm), ModelPlanner(llm)).run(State(text=TEXT, received=NOW, today=NOW))
    assert (s.outcome, s.reading.amount_paise, s.due) == ("case", 640_00, date(2026, 12, 21))
    assert seen[1]["format"]["properties"]["tool"]["enum"] == ["find_rule", "read_again"]


def test_nonsense_from_the_model_falls_back():
    llm, _ = fake({"kind": "lottery"}, {"tool": "x"}, {"tool": "x"})
    s = Agent(ModelReader(llm)).run(State(text="Rs 90 debited to Asha via UPI but failed", received=NOW, today=NOW))
    assert s.reading.kind is Kind.UPI_TRANSFER and s.readers_used == ["built-in reader"]
