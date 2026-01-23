import json
import sys


def main() -> None:
    text = sys.stdin.read()
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        print(json.dumps({"valid": False, "line": exc.lineno, "column": exc.colno, "message": exc.msg}))
        return
    kind = type(data).__name__
    size = len(data) if isinstance(data, list | dict) else None
    print(json.dumps({"valid": True, "type": kind, "size": size}))


if __name__ == "__main__":
    main()
