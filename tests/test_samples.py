"""Every prompt in the UI sidebar must run through the real pipeline and give its stated urgency."""
import pytest

from app.main import TriageRequest, api_triage
from app.samples import SAMPLES


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)


@pytest.mark.parametrize("s", SAMPLES, ids=[f"{s['lang']}-{s['text'][:28]}" for s in SAMPLES])
def test_sample_gives_stated_urgency(s):
    r = api_triage(TriageRequest(text=s["text"], lang=s["lang"]))
    if s.get("then"):
        assert not r["done"], "a two-turn sample must ask its follow-up question first"
        r = api_triage(TriageRequest(text=s["then"], lang=s["lang"], profile=r["profile"], asked=r["asked"]))
    assert r["done"], f"sample ended on a question: {r['spoken']}"
    assert r["result"].level == s["expect"], (s["text"], r["result"].level_name)
    if s["expect"] == 3:
        assert "108" in r["spoken"]


def test_samples_cover_all_three_languages_and_levels():
    assert {s["lang"] for s in SAMPLES} == {"en", "hi", "te"}
    assert {s["expect"] for s in SAMPLES} == {0, 1, 2, 3}
