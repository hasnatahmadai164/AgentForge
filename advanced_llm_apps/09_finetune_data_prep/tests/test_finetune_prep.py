import json

import pytest
from fastapi.testclient import TestClient
from finetune_prep import check_example, prepare, prepare_files, read_jsonl
from finetune_prep_api import app


def ex(user="what is 2+2?", bot="4", system=None):
    msgs = [{"role": "user", "content": user}, {"role": "assistant", "content": bot}]
    if system:
        msgs.insert(0, {"role": "system", "content": system})
    return {"messages": msgs}


@pytest.mark.parametrize(
    "row, reason",
    [
        (None, "no messages list"),
        ({"messages": "x"}, "no messages list"),
        ({"messages": [{"role": "user", "content": "hi"}]}, "too few messages"),
        ({"messages": [{"role": "user", "content": "hi"}, {"role": "robot", "content": "x"}]}, "bad message shape"),
        ({"messages": [{"role": "user", "content": " "}, {"role": "assistant", "content": "x"}]}, "empty message"),
        (
            {"messages": [{"role": "assistant", "content": "a"}, {"role": "user", "content": "b"}]},
            "must end with an assistant message",
        ),
        ({"messages": [{"role": "system", "content": "a"}, {"role": "assistant", "content": "b"}]}, "no user message"),
        (
            {
                "messages": [
                    {"role": "user", "content": "a"},
                    {"role": "user", "content": "b"},
                    {"role": "assistant", "content": "c"},
                ]
            },
            "roles do not alternate",
        ),
    ],
)
def test_check_example_reasons(row, reason):
    assert check_example(row) == reason


def test_good_rows_pass():
    assert check_example(ex()) is None
    assert check_example(ex(system="be brief")) is None


def test_prepare_drops_dups_and_reports():
    rows = [ex("q1", "a1"), ex("Q1 ", "A1"), ex("q2", "a2"), None, {"messages": []}]
    train, val, report = prepare(rows, validation_fraction=0.0)
    assert report.read == 5 and report.kept == 2 and len(train) == 2 and val == []
    assert report.dropped["duplicate"] == 1
    assert report.dropped["no messages list"] == 1 and report.dropped["too few messages"] == 1


def test_token_limit():
    rows = [ex("word " * 500, "ok"), ex("short", "ok")]
    train, _, report = prepare(rows, max_tokens=100, validation_fraction=0.0)
    assert len(train) == 1 and report.dropped["over token limit"] == 1


def test_pii_is_scrubbed():
    rows = [ex("mail me at sam@example.com please", "sure")]
    train, _, report = prepare(rows, validation_fraction=0.0)
    assert "sam@example.com" not in json.dumps(train) and report.pii_rows == 1
    keep, _, report2 = prepare(rows, validation_fraction=0.0, scrub_pii=False)
    assert "sam@example.com" in json.dumps(keep) and report2.pii_rows == 0


def test_split_is_deterministic_and_disjoint():
    rows = [ex(f"question number {i}", f"answer {i}") for i in range(50)]
    t1, v1, _ = prepare(rows, validation_fraction=0.2, seed=3)
    t2, v2, _ = prepare(rows, validation_fraction=0.2, seed=3)
    assert (t1, v1) == (t2, v2)
    assert len(v1) == 10 and len(t1) == 40
    assert not {json.dumps(r) for r in t1} & {json.dumps(r) for r in v1}


def test_tiny_dataset_still_gets_a_validation_row():
    train, val, _ = prepare([ex("a one", "b"), ex("c two", "d")], validation_fraction=0.1)
    assert len(train) == 1 and len(val) == 1


def test_files_round_trip(tmp_path):
    src = tmp_path / "raw.jsonl"
    src.write_text("\n".join([json.dumps(ex(f"q {i}", f"a {i}")) for i in range(10)] + ["{broken"]), encoding="utf-8")
    report = prepare_files(src, tmp_path / "out", validation_fraction=0.2)
    assert report.kept == 10 and report.dropped["no messages list"] == 1
    assert len(read_jsonl(tmp_path / "out" / "train.jsonl")) == 8
    assert json.loads((tmp_path / "out" / "report.json").read_text())["validation"] == 2


def test_api():
    client = TestClient(app)
    good = ex("hello there", "hi")
    bad = {"messages": [{"role": "user", "content": "x"}, {"role": "user", "content": "y"}]}
    out = client.post("/finetune/validate", json={"examples": [good, bad]}).json()
    assert out["valid"] == 1 and "1" in out["invalid"]
    prep = client.post("/finetune/prepare", json={"examples": [good, good], "validation_fraction": 0}).json()
    assert len(prep["train"]) == 1 and prep["report"]["dropped"] == {"duplicate": 1}
    assert client.post("/finetune/prepare", json={"examples": []}).status_code == 422
