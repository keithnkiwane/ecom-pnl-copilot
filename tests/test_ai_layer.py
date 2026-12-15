import json

import pytest

import build_demo
from pnl import claude, explain


def test_every_preset_answer_is_cited_and_verified(full_model):
    ans = explain.all_answers(full_model)
    assert len(ans) == 12 and all(len(v) == len(explain.QUESTIONS) for v in ans.values())
    for m in ans.values():
        for a in m.values():
            assert a["source"] == "template" and a["verified"] and explain.check_answer(a["text"], a["facts"]) == []


def test_answer_numbers_match_engine(full_model):
    a = explain.answer(full_model, "profit", "2026-09")
    shown = {f["label"]: f["value"] for f in a["facts"]}
    assert shown["Net profit Sep 2026"] == pytest.approx(full_model.pnl.net_profit["2026-09"])
    assert shown["Net profit Aug 2026"] == pytest.approx(full_model.pnl.net_profit["2026-08"])


def test_sku_answer_names_the_money_losing_sku(full_model):
    assert explain.answer(full_model, "sku", "2026-11")["text"].startswith("MUGSET is the one to fix or cut")


def test_check_answer_rejects_invented_numbers_and_missing_citations():
    facts = [{"id": "F1", "label": "x", "value": 1200, "display": "$1,200"}]
    assert explain.check_answer("Profit was $1,200 [F1].", facts) == []
    assert explain.check_answer("Profit was $1,300 [F1].", facts)       # number not in the cited fact
    assert explain.check_answer("Profit was $1,200.", facts)            # no citation
    assert explain.check_answer("Profit was $1,200 [F9].", facts)       # unknown citation


def test_claude_requires_api_key(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(RuntimeError, match="ANTHROPIC_API_KEY"):
        claude.ask_claude("q", [])


FACTS = [{"id": "F1", "label": "Net profit", "value": 9208.87, "display": "$9,209"}]


def _fake(text, seen):
    def post(url, headers, payload, timeout):
        seen.update(url=url, headers=headers, payload=payload)
        return {"content": [{"type": "text", "text": text}]}
    return post


def test_claude_request_shape_and_verified_reply():
    seen = {}
    out = claude.ask_claude("Why?", FACTS, api_key="test-key", post=_fake("Net profit was $9,209 [F1].", seen))
    assert seen["url"] == "https://api.anthropic.com/v1/messages"
    assert seen["headers"]["x-api-key"] == "test-key" and seen["headers"]["anthropic-version"] == "2023-06-01"
    assert "[F1] Net profit: $9,209" in seen["payload"]["messages"][0]["content"]
    assert "ONLY from the FACTS" in seen["payload"]["system"]
    assert out["source"] == "claude" and out["verified"]


def test_claude_reply_with_invented_number_is_rejected():
    with pytest.raises(claude.UnverifiedAnswer):
        claude.ask_claude("Why?", FACTS, api_key="k", post=_fake("Net profit was $12,000 [F1].", {}))


def test_demo_export_is_complete_and_labelled(tmp_path, full_model):
    data = build_demo.build(_raw(full_model, tmp_path))
    s = json.dumps(data, allow_nan=False)  # no NaN leaks into the JSON
    assert data["meta"]["synthetic"] is True and "offline" in data["meta"]["ai_label"]
    assert len(data["months"]) == 12 and len(data["bridge"]) == 11 and set(data["answers"]) == set(data["months"])
    assert len(s) > 10_000


def _raw(model, tmp_path):
    from pnl import datagen
    datagen.write(tmp_path / "raw")
    return tmp_path / "raw"
