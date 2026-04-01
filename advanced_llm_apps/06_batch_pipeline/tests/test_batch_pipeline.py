import asyncio
import json

import pytest
from batch_pipeline import finished_ids, llm_processor, read_jsonl, run_batch
from batch_pipeline_api import Jobs, app, get_jobs
from fastapi.testclient import TestClient

from agentforge.llm.fake import FakeChatModel


def write(path, rows):
    path.write_text("\n".join(json.dumps(r) for r in rows), encoding="utf-8")


async def no_sleep(_):
    return None


async def upper(text):
    return text.upper()


def test_basic_run(tmp_path):
    src, out = tmp_path / "in.jsonl", tmp_path / "out.jsonl"
    write(src, [{"id": "a", "text": "x"}, {"id": "b", "text": "y"}])
    report = asyncio.run(run_batch(src, out, upper))
    assert (report.total, report.done, report.failed) == (2, 2, 0)
    assert {json.loads(line)["output"] for line in out.read_text().splitlines()} == {"X", "Y"}


def test_rerun_skips_finished_work(tmp_path):
    src, out = tmp_path / "in.jsonl", tmp_path / "out.jsonl"
    write(src, [{"id": str(i), "text": "t"} for i in range(4)])
    out.write_text(json.dumps({"id": "0", "output": "T"}) + "\n" + '{"id": "1", "outp', encoding="utf-8")
    seen = []

    async def proc(text):
        seen.append(text)
        return "T"

    report = asyncio.run(run_batch(src, out, proc))
    assert report.skipped == 1 and report.done == 3
    assert finished_ids(out) == {"0", "1", "2", "3"}
    assert len(seen) == 3


def test_retry_then_success(tmp_path):
    src, out = tmp_path / "in.jsonl", tmp_path / "out.jsonl"
    write(src, [{"id": "a", "text": "x"}])
    attempts = {"n": 0}

    async def flaky(text):
        attempts["n"] += 1
        if attempts["n"] < 3:
            raise TimeoutError("slow")
        return "ok"

    report = asyncio.run(run_batch(src, out, flaky, retries=2, sleep=no_sleep))
    assert report.done == 1 and attempts["n"] == 3


def test_permanent_failure_is_reported_not_raised(tmp_path):
    src, out = tmp_path / "in.jsonl", tmp_path / "out.jsonl"
    write(src, [{"id": "good", "text": "g"}, {"id": "bad", "text": "b"}])

    async def proc(text):
        if text == "b":
            raise ValueError("nope")
        return "fine"

    report = asyncio.run(run_batch(src, out, proc, retries=1, sleep=no_sleep))
    assert report.done == 1 and report.failed == 1
    assert "ValueError" in report.errors["bad"]


def test_concurrency_is_capped(tmp_path):
    src, out = tmp_path / "in.jsonl", tmp_path / "out.jsonl"
    write(src, [{"id": str(i), "text": "t"} for i in range(12)])
    live = {"now": 0, "peak": 0}

    async def proc(text):
        live["now"] += 1
        live["peak"] = max(live["peak"], live["now"])
        await asyncio.sleep(0.01)
        live["now"] -= 1
        return "x"

    asyncio.run(run_batch(src, out, proc, concurrency=3))
    assert live["peak"] == 3


@pytest.mark.parametrize(
    "lines, message",
    [
        ('{"id": "a"}', "needs id and text"),
        ("not json", "not valid json"),
        ('{"id": "a", "text": "x"}\n{"id": "a", "text": "y"}', "unique"),
    ],
)
def test_input_validation(tmp_path, lines, message):
    p = tmp_path / "in.jsonl"
    p.write_text(lines, encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        read_jsonl(p)


def test_llm_processor():
    proc = llm_processor(FakeChatModel.scripted(["summary"]), "summarize")
    assert asyncio.run(proc("long text")) == "summary"


def test_api(tmp_path):
    from batch_pipeline_api import get_llm

    app.dependency_overrides[get_llm] = lambda: FakeChatModel.scripted(["done"])
    jobs = Jobs()
    app.dependency_overrides[get_jobs] = lambda: jobs
    client = TestClient(app)
    body = {"instruction": "label it", "items": [{"id": "1", "text": "a"}, {"id": "2", "text": "b"}]}
    job_id = client.post("/batch/jobs", json=body).json()["job_id"]
    state = client.get(f"/batch/jobs/{job_id}").json()
    assert state["state"] == "finished" and state["report"]["done"] == 2
    assert client.get("/batch/jobs/nope").status_code == 404
    dup = {**body, "items": [{"id": "1", "text": "a"}, {"id": "1", "text": "b"}]}
    assert client.post("/batch/jobs", json=dup).status_code == 422
    app.dependency_overrides.clear()
