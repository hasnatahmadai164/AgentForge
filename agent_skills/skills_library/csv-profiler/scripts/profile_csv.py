import csv
import json
import sys


def to_float(value: str):
    try:
        return float(value)
    except ValueError:
        return None


def main() -> None:
    reader = csv.DictReader(sys.stdin)
    rows = list(reader)
    report = {"rows": len(rows), "columns": {}}
    for name in reader.fieldnames or []:
        values = [r[name] for r in rows]
        present = [v for v in values if v not in ("", None)]
        info = {"missing": len(values) - len(present), "unique": len(set(present))}
        numbers = [n for n in (to_float(v) for v in present) if n is not None]
        if present and len(numbers) == len(present):
            info.update(min=min(numbers), max=max(numbers), mean=round(sum(numbers) / len(numbers), 4))
        report["columns"][name] = info
    json.dump(report, sys.stdout, indent=2)


if __name__ == "__main__":
    main()
