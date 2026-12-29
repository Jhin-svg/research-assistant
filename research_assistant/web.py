"""The web page. It only shows what answer.py and check.py return.

Run: python -m research_assistant.web     then open http://127.0.0.1:8321

Opening a page (GET) never calls the model. Only pressing a button (POST) can.
"""
import re
import webbrowser
from collections import Counter
from threading import Timer

import anthropic
from flask import Flask, abort, redirect, render_template, request, url_for

from . import answer, check, llm
from .passages import load_passages
from .paths import load_questions, load_sources
from .search import Index

PORT = 8321
HOSTS = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}
MAX_QUESTION = 300

KINDS = {"premise": "Problem with the question", "disagree": "Sources disagree",
         "agree": "Sources agree", "single": "One source only", None: "Not part of any finding"}
MARKS = {check.SUPPORTED: ("good", "Supported"), check.PARTLY: ("partly", "Partly supported"),
         check.NOT: ("bad", "Not supported"), check.NO_QUOTE: ("bad", "Quote not found"),
         check.UNCHECKED: ("open", "Not checked")}
SYMBOLS = [(r"\{([=<>\-])\}", r"\1"), (r"\{?\\sim\}?", "~"), (r"\\approx\s?", "≈"),
           (r"\\geq\s?", "≥"), (r"\\leq\s?", "≤"), (r"\\times\s?", "×"), (r"\\beta", "β"),
           (r"\\Delta", "Δ"), (r"\\rho", "ρ"), (r"---", "—")]


class SavedOnly:
    """Stands in for the API client while a page is only being shown."""

    @property
    def messages(self):
        raise RuntimeError("no model calls while showing a page")


def pretty(text):
    """Turn leftover formula code such as \\sim into the symbol. For display only."""
    for pattern, symbol in SYMBOLS:
        text = re.sub(pattern, symbol, text)
    return text


def split_at_quote(text, quote):
    """The text before, inside and after the quote, so the page can highlight it."""
    words = quote.split()
    match = re.search(r"\s+".join(map(re.escape, words)), text) if words else None
    if not match:
        return text, "", ""
    return text[:match.start()], match.group(), text[match.end():]


def view(result, checks, passages, sources):
    """Everything the template needs, so the template holds no logic of its own."""
    groups, number = [], 0
    for kind, summary, claims in answer.grouped(result):
        cards = []
        for claim in claims:
            number += 1
            verdict = checks[claim["number"]]
            css, label = MARKS[verdict["verdict"]]
            reason = verdict["reason"] if css != "open" else "This claim still needs its second check."
            passage = passages.get(claim["passage_id"])
            source = sources.get(claim["passage_id"].split(":")[0], {})
            parts = split_at_quote(passage["text"], claim["quote"]) if passage else ("", "", "")
            cards.append({
                "id": f"claim-{number}", "claim": claim["claim"], "quote": pretty(claim["quote"]),
                "css": css, "verdict": label, "reason": reason, "source": source,
                "section": passage["section"] if passage else "", "passage_id": claim["passage_id"],
                "parts": [pretty(part) for part in parts],
            })
        groups.append({"kind": kind or "ungrouped", "label": KINDS[kind], "summary": summary, "cards": cards,
                       "weak": sum(card["css"] in ("partly", "bad") for card in cards)})
    counts = Counter(c["verdict"] for c in checks.values())
    tally = [(css, label.lower(), counts[verdict]) for verdict, (css, label) in MARKS.items() if counts[verdict]]
    return {"question": result["question"], "groups": groups, "gaps": result["gaps"],
            "problems": result["problems"], "total": len(checks), "tally": tally,
            "unchecked": counts[check.UNCHECKED]}


def explain(error):
    """What went wrong and what to do about it."""
    if isinstance(error, SystemExit):
        return str(error)
    if isinstance(error, anthropic.AuthenticationError):
        return "The API key was refused. Check the key in your .env file, then restart."
    if isinstance(error, anthropic.APIConnectionError):
        return "Claude could not be reached. Check your internet connection and ask again."
    if isinstance(error, anthropic.RateLimitError):
        return "Too many requests at once. Wait a minute and ask again."
    return "The model did not return a usable answer. Ask again, or word the question differently."


def create_app(passages=None):
    app = Flask(__name__)
    passages = passages or load_passages()
    index = Index(passages)
    by_id = {p["id"]: p for p in passages}
    sources = {s["id"]: s for s in load_sources()}
    examples = [q["question"] for q in load_questions() if q["split"] == "dev"]

    @app.before_request
    def only_this_computer():
        """Stop other websites from using this page to spend money or read answers."""
        if request.host not in HOSTS:
            abort(403)
        if request.method == "POST" and request.headers.get("Origin") not in {f"http://{h}" for h in HOSTS}:
            abort(403)

    @app.after_request
    def lock_down(response):
        response.headers["Content-Security-Policy"] = (
            "default-src 'none'; style-src 'self'; script-src 'self'; img-src 'self'; "
            "form-action 'self'; base-uri 'none'; frame-ancestors 'none'")
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "same-origin"
        return response

    def page(status=200, **values):
        values = {"question": "", "result": None, "error": None, "examples": [], **values}
        return render_template("index.html", spent=llm.spent(), budget=llm.BUDGET,
                               papers=len(sources), max_question=MAX_QUESTION, **values), status

    def home(status=200, **values):
        listed = [(q, answer.saved_answer(q, index) is not None) for q in examples]
        return page(status, examples=listed, **values)

    @app.get("/")
    def start():
        question = clean(request.args.get("q", ""))
        if not question:
            return home()
        saved = answer.saved_answer(question, index)
        if saved is None:
            return home(question=question)
        checks = check.check_claims(saved["claims"], passages, SavedOnly()) if saved["claims"] else {}
        return page(question=question, result=view(saved, checks, by_id, sources))

    @app.post("/ask")
    def ask():
        question = clean(request.form.get("question", ""))
        if not question:
            return home(400, error="Type a question first.")
        if len(question) > MAX_QUESTION:
            return home(400, question=question, error=f"Keep the question under {MAX_QUESTION} characters.")
        try:
            result = answer.answer_question(question, index)
            if result["claims"]:
                check.check_claims(result["claims"], passages)
        except (SystemExit, RuntimeError, ValueError, anthropic.APIError) as error:
            return home(502, question=question, error=explain(error))
        return redirect(url_for("start", q=question), code=303)

    return app


def clean(question):
    return " ".join(question.split())


def main():
    app = create_app()
    print(f"Open http://127.0.0.1:{PORT}   (press Ctrl+C here to stop)")
    Timer(1, webbrowser.open, [f"http://127.0.0.1:{PORT}"]).start()
    app.run(host="127.0.0.1", port=PORT, debug=False)


if __name__ == "__main__":
    main()
