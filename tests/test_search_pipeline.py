import pytest

from research_assistant.evaluate_search import evaluate
from research_assistant.extract import from_html
from research_assistant.passages import make_passages
from research_assistant.search import Index, stem, tokenize

PAPER = b"""<html><nav>Menu</nav><article class="ltx_document">
<h1 class="ltx_title">A Trial</h1><div class="ltx_authors"><p class="ltx_p">Ann</p></div>
<section><h2 class="ltx_title"><span>1 </span>Results</h2>
<p class="ltx_p">Tasks took <math alttext="19\\%"><mi>junk</mi></math> longer.</p>
<table><tr class="ltx_tr"><td class="ltx_td"><p class="ltx_p">Speed</p></td>
<td class="ltx_td">21</td></tr></table></section>
<section class="ltx_bibliography"><h2 class="ltx_title">References</h2>
<p class="ltx_p">Someone, 2020</p></section></article></html>"""


def test_html_keeps_text_and_tables_but_not_references():
    parts = from_html(PAPER)
    assert parts == [("1 Results", "Tasks took 19% longer."), ("1 Results", "Speed | 21")]


def test_html_error_page_is_rejected():
    with pytest.raises(ValueError):
        from_html(b"<html>Not found</html>")


def test_passages_lose_no_words_and_respect_limits():
    parts = [("A", "One two three. Four five six. " * 5), ("A", "seven eight"), ("B", "nine")]
    passages = make_passages("p", parts, max_words=10)
    assert " ".join(p["text"] for p in passages).split() == " ".join(t for _, t in parts).split()
    assert all(len(p["text"].split()) <= 10 for p in passages)
    assert passages[-1]["section"] == "B" and passages[-1]["text"] == "nine"
    assert len({p["id"] for p in passages}) == len(passages)


def test_numbers_stay_whole():
    assert tokenize("The 19% slowdown (p = 0.086)") == ["19%", "slowdown", "p", "0.086"]


def passage(n, source, text):
    return {"id": f"{source}:{n}", "source": source, "section": "", "text": text}


def test_rare_words_beat_common_ones():
    index = Index([
        passage(1, "a", "developers developers developers"),
        passage(2, "b", "developers fix vulnerabilities"),
        passage(3, "c", "developers write tests"),
    ])
    assert index.search("developers vulnerabilities")[0]["source"] == "b"


def test_every_matching_paper_gets_its_own_places():
    many = [passage(n, "a", "copilot speed") for n in range(9)]
    results = Index(many + [passage(1, "b", "copilot and other much longer text")]).search("copilot")
    assert [r["source"] for r in results] == ["a", "a", "a", "b"]


def test_abstract_comes_with_a_matching_paper_only():
    abstract = {**passage(1, "a", "we ran a trial"), "section": "Abstract."}
    other = {**passage(1, "b", "we ran a survey"), "section": "Abstract."}
    results = Index([abstract, passage(2, "a", "copilot speed"), other]).search("copilot")
    assert [r["id"] for r in results] == ["a:1", "a:2"]


def test_no_matching_words_gives_no_results():
    assert Index([passage(1, "a", "copilot")]).search("salaries") == []


def test_related_word_forms_match():
    assert stem("developers") == stem("developer") == stem("development")
    assert stem("vulnerabilities") == stem("vulnerability") and stem("less") == "less"


def test_nested_table_text_appears_once():
    nested = PAPER.replace(b'<td class="ltx_td">21</td>', b"""<td class="ltx_td"><table>
<tr class="ltx_tr"><td class="ltx_td">21</td></tr></table></td>""")
    assert from_html(nested)[1:] == [("1 Results", "Speed | 21")]


def test_evaluation_counts_only_the_right_paper():
    index = Index([passage(1, "a", "copilot saved time"), passage(2, "b", "copilot cost time")])
    question = {"id": "q", "question": "copilot time",
                "evidence": {"a": ["saved time"], "b": ["saved time"]}}
    found, expected, _ = evaluate(index, [question])
    assert (found, expected) == (1, 2)
