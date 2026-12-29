"""The only place that talks to Claude. Tracks cost and enforces a budget."""
import json
import os
import sys
from threading import Lock

import anthropic
from dotenv import load_dotenv

from .paths import DATA, ROOT

FAST = "claude-haiku-5-5"
PRICES = {FAST: (0.10, 0.50)}  # dollars per million tokens: input, output
BUDGET = 10.00  # dollars, for the whole project
SPEND = DATA / "processed" / "spend.jsonl"  # one line per call, never committed
SPEND_LOCK = Lock()  # the checker makes several calls at once


def spent():
    if not SPEND.exists():
        return 0.0
    with SPEND_LOCK, SPEND.open(encoding="utf-8") as lines:
        return sum(json.loads(line)["dollars"] for line in lines)


def record(model, usage):
    price_in, price_out = PRICES[model]
    dollars = (usage.input_tokens * price_in + usage.output_tokens * price_out) / 1e6
    SPEND.parent.mkdir(parents=True, exist_ok=True)
    with SPEND_LOCK, SPEND.open("a", encoding="utf-8") as out:
        out.write(json.dumps({
            "model": model, "input": usage.input_tokens,
            "output": usage.output_tokens, "dollars": dollars,
        }) + "\n")


def make_client():
    load_dotenv(ROOT / ".env")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("No API key. Copy .env.example to .env and add your key there.")
    return anthropic.Anthropic()


def ask_json(client, model, system, prompt, schema, effort="low", max_tokens=4000):
    """Send one request and return the reply as a dict that matches schema."""
    if spent() >= BUDGET:
        sys.exit(f"Stopped: this project has reached its ${BUDGET:.2f} budget.")
    response = client.messages.create(
        model=model,
        max_tokens=max_tokens,
        system=system,
        messages=[{"role": "user", "content": prompt}],
        output_config={
            "effort": effort,
            "format": {"type": "json_schema", "schema": schema},
        },
    )
    record(model, response.usage)
    if response.stop_reason != "end_turn":
        raise RuntimeError(f"No usable reply from {model}: {response.stop_reason}")
    text = next(b.text for b in reversed(response.content) if b.type == "text")
    return json.loads(text)
