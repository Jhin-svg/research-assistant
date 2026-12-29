import pytest

from research_assistant import answer, check, llm, web

HOST = f"127.0.0.1:{web.PORT}"
PASSAGES = [
    {"id": "metr-2025:001", "source": "metr-2025", "section": "Abstract",
     "text": "Before. AI tooling slowed\ndevelopers down. <script>alert(1)</script> t{=}0"},
    {"id": "google-2024:001", "source": "google-2024", "section": "Abstract", "text": "Developers were faster."},
]
REPLY = {
    "claims": [{"number": 1, "claim": "AI was <b>slower</b>", "passage_id": "metr-2025:001",
                "quote": "AI tooling slowed developers down."}],
    "findings": [{"kind": "single", "summary": "One trial.", "claim_numbers": [1]}],
    "gaps": ["Nothing on cost."],
}


@pytest.fixture
def calls(tmp_path, monkeypatch):
    seen = []

    def fake(client, model, system, prompt, schema, **options):
        client.messages  # the real call needs this too, so SavedOnly is tested
        seen.append(system)
        return REPLY if system == answer.SYSTEM else {"reason": "Wrong way round.", "verdict": check.NOT}

    monkeypatch.setattr(answer, "ANSWERS", tmp_path / "answers")
    monkeypatch.setattr(check, "CHECKS", tmp_path / "checks")
    monkeypatch.setattr(llm, "SPEND", tmp_path / "spend.jsonl")
    monkeypatch.setattr(llm, "ask_json", fake)
    monkeypatch.setattr(llm, "make_client", lambda: type("Client", (), {"messages": None})())
    return seen


@pytest.fixture
def browser(calls):
    return web.create_app(PASSAGES).test_client()


def get(browser, question=""):
    return browser.get("/", query_string={"q": question}, headers={"Host": HOST})


def ask(browser, question="Were developers slower?", origin=f"http://{HOST}"):
    return browser.post("/ask", data={"question": question}, headers={"Host": HOST, "Origin": origin})


def test_opening_a_page_never_calls_the_model(browser, calls):
    assert get(browser).status_code == 200
    assert get(browser, "Were developers slower?").status_code == 200
    assert calls == []


def test_asking_shows_the_claim_its_quote_and_a_failed_check(browser, calls):
    assert ask(browser).status_code == 303
    assert len(calls) == 2
    html = get(browser, "Were developers slower?").text
    assert len(calls) == 2
    assert "<mark>AI tooling slowed\ndevelopers down.</mark>" in html
    assert "Not supported" in html and "Wrong way round." in html
    assert "1 of its 1 claims was not fully supported" in html
    assert "Nothing on cost." in html and "t=0" in html


def test_text_from_papers_and_models_cannot_run_as_code(browser):
    ask(browser)
    html = get(browser, "Were developers slower?").text
    assert "<script>alert" not in html and "&lt;script&gt;alert" in html
    assert "<b>slower" not in html
    assert "default-src 'none'" in get(browser).headers["Content-Security-Policy"]


def test_claims_without_a_saved_verdict_say_so(browser, tmp_path):
    ask(browser)
    for file in (tmp_path / "checks").iterdir():
        file.unlink()
    html = get(browser, "Were developers slower?").text
    assert "Not checked" in html and "Check the 1 unchecked" in html


def test_other_websites_cannot_use_it(browser, calls):
    assert ask(browser, origin="https://evil.example").status_code == 403
    assert browser.get("/", headers={"Host": "evil.example"}).status_code == 403
    assert calls == []


def test_problems_are_explained(browser, monkeypatch):
    assert "Type a question first" in ask(browser, " ").text
    assert "under 300 characters" in ask(browser, "x" * 301).text

    def out_of_budget(*args, **kwargs):
        raise SystemExit("Stopped: this project has reached its $10.00 budget.")
    monkeypatch.setattr(llm, "ask_json", out_of_budget)
    assert "has reached its $10.00 budget" in ask(browser).text


def test_quote_that_is_not_there_is_not_highlighted():
    assert web.split_at_quote("some text", "other") == ("some text", "", "")
