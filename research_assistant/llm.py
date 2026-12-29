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
LONG_PROMPT = 100_000  # above this many tokens, prices are five times higher
SEARCH_PRICE = 0.01  # dollars per web search
MAX_SEARCHES = 2  # per question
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
    if usage.input_tokens > LONG_PROMPT:
        price_in, price_out = price_in * 5, price_out * 5
    tools = getattr(usage, "server_tool_use", None)
    searches = tools.web_search_requests if tools else 0
    dollars = (usage.input_tokens * price_in + usage.output_tokens * price_out) / 1e6 + searches * SEARCH_PRICE
    SPEND.parent.mkdir(parents=True, exist_ok=True)
    with SPEND_LOCK, SPEND.open("a", encoding="utf-8") as out:
        out.write(json.dumps({
            "model": model, "input": usage.input_tokens,
            "output": usage.output_tokens, "searches": searches, "dollars": dollars,
        }) + "\n")


def make_client():
    load_dotenv(ROOT / ".env")
    if not os.environ.get("ANTHROPIC_API_KEY"):
        sys.exit("No API key. Copy .env.example to .env and add your key there.")
    return anthropic.Anthropic()


def check_budget():
    if spent() >= BUDGET:
        sys.exit(f"Stopped: this project has reached its ${BUDGET:.2f} budget.")


def ask_json(client, model, system, prompt, schema, effort="low", max_tokens=4000):
    """Send one request and return the reply as a dict that matches schema."""
    check_budget()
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


def web_search(client, system, question):
    """Let the model search the web. Return the addresses it found and its reply."""
    check_budget()
    response = client.messages.create(
        model=FAST,
        max_tokens=4000,
        system=system,
        messages=[{"role": "user", "content": question}],
        tools=[{"type": "web_search_20250305", "name": "web_search", "max_uses": MAX_SEARCHES}],
        output_config={"effort": "low"},
    )
    record(FAST, response.usage)
    found = [result.url for block in response.content if block.type == "web_search_tool_result"
             and isinstance(block.content, list) for result in block.content]  # not a list if it failed
    if response.stop_reason == "refusal" or not found:
        raise RuntimeError(f"The web search found nothing: {response.stop_reason}")
    return found, "\n".join(b.text for b in response.content if b.type == "text")
