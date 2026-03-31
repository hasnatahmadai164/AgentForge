"""Run a prompt over a big jsonl file without babysitting it. Work is concurrent,
failures are retried, and a rerun picks up where the last run stopped."""

import asyncio
import json
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import HumanMessage, SystemMessage


@dataclass
class BatchReport:
    total: int = 0
    done: int = 0
    skipped: int = 0
    failed: int = 0
    errors: dict[str, str] = field(default_factory=dict)


def read_jsonl(path: Path) -> list[dict[str, object]]:
    rows = []
    with path.open(encoding="utf-8") as fh:
        for n, line in enumerate(fh, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"line {n} is not valid json") from exc
            if "id" not in row or "text" not in row:
                raise ValueError(f"line {n} needs id and text")
            rows.append(row)
    ids = [str(r["id"]) for r in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("ids must be unique")
    return rows


def finished_ids(out_path: Path) -> set[str]:
    if not out_path.exists():
        return set()
    done = set()
    for line in out_path.read_text(encoding="utf-8").splitlines():
        try:
            done.add(str(json.loads(line)["id"]))
        except (json.JSONDecodeError, KeyError):
            continue  # a half written last line after a crash is fine, we redo it
    return done


def _end_with_newline(path: Path) -> None:
    # a crash can leave a torn last line, the next append must not glue onto it
    if path.exists() and path.stat().st_size and not path.read_bytes().endswith(b"\n"):
        with path.open("a", encoding="utf-8") as fh:
            fh.write("\n")


Processor = Callable[[str], Awaitable[str]]


def llm_processor(llm: BaseChatModel, instruction: str) -> Processor:
    async def run(text: str) -> str:
        reply = await llm.ainvoke([SystemMessage(content=instruction), HumanMessage(content=text)])
        return str(reply.content)

    return run


async def run_batch(
    in_path: Path,
    out_path: Path,
    process: Processor,
    concurrency: int = 5,
    retries: int = 2,
    backoff: float = 0.5,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
) -> BatchReport:
    rows = read_jsonl(in_path)
    already = finished_ids(out_path)
    todo = [r for r in rows if str(r["id"]) not in already]
    report = BatchReport(total=len(rows), skipped=len(rows) - len(todo))
    sem = asyncio.Semaphore(concurrency)
    write_lock = asyncio.Lock()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    async def one(fh: object, row: dict[str, object]) -> None:
        rid = str(row["id"])
        async with sem:
            last = ""
            for attempt in range(retries + 1):
                try:
                    result = await process(str(row["text"]))
                except Exception as exc:
                    last = f"{exc.__class__.__name__}: {exc}"
                    if attempt < retries:
                        await sleep(backoff * 2**attempt)
                    continue
                async with write_lock:
                    fh.write(json.dumps({"id": rid, "output": result}) + "\n")  # type: ignore[attr-defined]
                    fh.flush()  # type: ignore[attr-defined]
                report.done += 1
                return
            report.failed += 1
            report.errors[rid] = last

    _end_with_newline(out_path)
    with out_path.open("a", encoding="utf-8") as fh:
        await asyncio.gather(*(one(fh, r) for r in todo))
    return report
