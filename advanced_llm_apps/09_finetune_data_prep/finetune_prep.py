"""Get a chat dataset ready for fine tuning: validate the format, scrub personal data,
drop duplicates and oversized rows, split into train and validation, and report."""

import hashlib
import json
import random
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from agentforge.guardrails.pii import redact_pii
from agentforge.tokens import count_tokens

ROLES = {"system", "user", "assistant"}


@dataclass
class PrepReport:
    read: int = 0
    kept: int = 0
    dropped: Counter[str] = field(default_factory=Counter)
    pii_rows: int = 0
    train: int = 0
    validation: int = 0
    tokens: int = 0
    max_tokens: int = 0

    def as_dict(self) -> dict[str, object]:
        return {**vars(self), "dropped": dict(self.dropped)}


def check_example(row: object) -> str | None:
    """returns a reason when the row is unusable, otherwise None"""
    if not isinstance(row, dict) or not isinstance(row.get("messages"), list):
        return "no messages list"
    msgs = row["messages"]
    if len(msgs) < 2:
        return "too few messages"
    for m in msgs:
        if not isinstance(m, dict) or m.get("role") not in ROLES or not isinstance(m.get("content"), str):
            return "bad message shape"
        if not m["content"].strip():
            return "empty message"
    roles = [m["role"] for m in msgs]
    if roles[-1] != "assistant":
        return "must end with an assistant message"
    if "user" not in roles:
        return "no user message"
    body = [r for r in roles if r != "system"]
    if any(a == b for a, b in zip(body, body[1:], strict=False)):
        return "roles do not alternate"
    if "system" in roles[1:]:
        return "system message must come first"
    return None


def example_tokens(row: dict[str, object]) -> int:
    # 4 extra tokens per message is the usual chat framing overhead
    return sum(count_tokens(m["content"]) + 4 for m in row["messages"])  # type: ignore[index, union-attr]


def fingerprint(row: dict[str, object]) -> str:
    joined = "\x1f".join(f"{m['role']}:{' '.join(m['content'].lower().split())}" for m in row["messages"])  # type: ignore[index, union-attr]
    return hashlib.sha256(joined.encode()).hexdigest()


def scrub(row: dict[str, object]) -> tuple[dict[str, object], bool]:
    changed = False
    out = []
    for m in row["messages"]:  # type: ignore[union-attr]
        text, findings = redact_pii(m["content"])
        changed = changed or bool(findings)
        out.append({"role": m["role"], "content": text})
    return {"messages": out}, changed


def prepare(
    rows: list[object],
    max_tokens: int = 4096,
    validation_fraction: float = 0.1,
    scrub_pii: bool = True,
    seed: int = 7,
) -> tuple[list[dict[str, object]], list[dict[str, object]], PrepReport]:
    report = PrepReport(read=len(rows))
    seen: set[str] = set()
    kept: list[dict[str, object]] = []
    for row in rows:
        problem = check_example(row)
        if problem:
            report.dropped[problem] += 1
            continue
        assert isinstance(row, dict)
        if scrub_pii:
            row, changed = scrub(row)
            report.pii_rows += int(changed)
        n = example_tokens(row)
        if n > max_tokens:
            report.dropped["over token limit"] += 1
            continue
        fp = fingerprint(row)
        if fp in seen:
            report.dropped["duplicate"] += 1
            continue
        seen.add(fp)
        report.tokens += n
        report.max_tokens = max(report.max_tokens, n)
        kept.append(row)

    random.Random(seed).shuffle(kept)  # seeded, so reruns give the same split
    n_val = int(len(kept) * validation_fraction)
    if validation_fraction > 0 and len(kept) >= 2:
        n_val = max(n_val, 1)
    validation, train = kept[:n_val], kept[n_val:]
    report.kept, report.train, report.validation = len(kept), len(train), len(validation)
    return train, validation, report


def read_jsonl(path: Path) -> list[object]:
    rows: list[object] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rows.append(json.loads(line))
        except json.JSONDecodeError:
            rows.append(None)  # counted as a bad row by check_example
    return rows


def write_jsonl(path: Path, rows: list[dict[str, object]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")


def prepare_files(src: Path, out_dir: Path, **kwargs: object) -> PrepReport:
    train, val, report = prepare(read_jsonl(src), **kwargs)  # type: ignore[arg-type]
    write_jsonl(out_dir / "train.jsonl", train)
    write_jsonl(out_dir / "validation.jsonl", val)
    (out_dir / "report.json").write_text(json.dumps(report.as_dict(), indent=2), encoding="utf-8")
    return report


if __name__ == "__main__":
    import sys

    if len(sys.argv) != 3:
        raise SystemExit("usage: python finetune_prep.py input.jsonl output_dir")
    print(json.dumps(prepare_files(Path(sys.argv[1]), Path(sys.argv[2])).as_dict(), indent=2))
