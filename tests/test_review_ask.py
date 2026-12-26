from types import SimpleNamespace

from vaani import ask, review

ITEMS = [{"kind": "fix", "text": "Your Form 16 shows Rs 26,994 but your AIS shows Rs 24,294, a gap of Rs 2,700. Ask your employer to fix its TDS return."}]


class FakeTF:
    def __init__(self, content):
        msg = SimpleNamespace(content=content)
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=lambda **kw: SimpleNamespace(choices=[SimpleNamespace(message=msg)])))


def test_review_reads_json_even_with_thinking():
    out = review.review(ITEMS, "note", FakeTF('<think>hmm</think> {"agrees": false, "problem": "says you owe tax"}'))
    assert out["agrees"] is False and "owe" in out["problem"]


def test_review_failure_is_not_a_verdict():
    class Broken:
        chat = None
    assert review.review(ITEMS, "note", Broken())["agrees"] is None


class Fake105B:
    def __init__(self, text):
        self.chat = SimpleNamespace(completions=lambda **kw: {"choices": [{"message": {"content": text}}]})


def test_answer_rejects_new_numbers():
    out = ask.answer(Fake105B("You must pay Rs 9,999 by 31 July."), ITEMS, "What should I do?")
    assert out["source"] == "fixed"


def test_answer_keeps_good_text():
    out = ask.answer(Fake105B("Ask your employer to fix its TDS return so the Rs 2,700 gap goes away."), ITEMS, "What should I do?")
    assert out["source"] == "sarvam-105b"
