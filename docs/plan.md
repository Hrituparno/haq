# Haq: build plan

Stack: Python 3.12+, FastAPI, SQLAlchemy, Postgres (SQLite for local use), Next.js static export, optional Ollama.

| Part | File | Proves itself with |
|---|---|---|
| Types | `haq/models.py` | used everywhere |
| Rules and dates | `haq/rules.py` | `tests/test_rules.py`: T+1, T+5, working days, late reversals |
| Built-in reader | `haq/reader.py` | `tests/test_reader.py` |
| Grounding | `haq/grounding.py` | `tests/test_grounding.py`: invented amounts and dates dropped |
| Scam and injection checks | `haq/safety.py` | `tests/test_safety.py` |
| Agent loop, tools, guard | `haq/agent.py` | `tests/test_agent.py`: a misbehaving planner cannot skip a check |
| Ollama reader and planner | `haq/llm.py` | `tests/test_llm.py`, against a fake server |
| Letters | `haq/letters.py` | `tests/test_cases.py` |
| Case lifecycle and storage | `haq/cases.py`, `haq/db.py` | `tests/test_cases.py` |
| API | `haq/api.py` | `tests/test_api.py`: workspace isolation, limits |
| Evaluation | `evals/` | dev set for tuning, held-out set scored separately |
| Web app | `web/` | browser run at phone and desktop width |

## Inputs most likely to bite

1. A debit SMS with no sign of failure: must not become a claim.
2. A transfer where person or shop is unclear: ask, do not guess, because the deadline differs.
3. Two amounts in one SMS (payment and balance): never use the balance.
4. A refund that arrives late: the refund closes, the compensation does not.
5. A real-looking refund SMS with a link or a PIN request: block it.
