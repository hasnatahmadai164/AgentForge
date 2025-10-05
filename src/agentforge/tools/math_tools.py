import ast
import operator as op
from collections.abc import Callable

from langchain_core.tools import tool

from agentforge.errors import ToolExecutionError

_bin: dict[type[ast.operator], Callable[[float, float], float]] = {
    ast.Add: op.add,
    ast.Sub: op.sub,
    ast.Mult: op.mul,
    ast.Div: op.truediv,
    ast.FloorDiv: op.floordiv,
    ast.Mod: op.mod,
    ast.Pow: op.pow,
}
_unary: dict[type[ast.unaryop], Callable[[float], float]] = {ast.USub: op.neg, ast.UAdd: op.pos}


def safe_eval(expression: str) -> float:
    """evaluate plain arithmetic without ever touching eval()"""

    def walk(node: ast.AST) -> float:
        if isinstance(node, ast.Expression):
            return walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, int | float):
            return node.value
        if isinstance(node, ast.BinOp) and type(node.op) in _bin:
            left, right = walk(node.left), walk(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 100:
                raise ToolExecutionError("exponent too large")
            return _bin[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _unary:
            return _unary[type(node.op)](walk(node.operand))
        raise ToolExecutionError("only basic arithmetic is allowed")

    if len(expression) > 200:
        raise ToolExecutionError("expression too long")
    try:
        return walk(ast.parse(expression.strip(), mode="eval"))
    except ZeroDivisionError as exc:
        raise ToolExecutionError("division by zero") from exc
    except SyntaxError as exc:
        raise ToolExecutionError("could not parse expression") from exc


@tool
def calculator(expression: str) -> str:
    """Evaluate an arithmetic expression such as '(12 + 8) * 3 / 4'."""
    try:
        value = safe_eval(expression)
    except ToolExecutionError as exc:
        return f"error: {exc}"
    return str(int(value)) if float(value).is_integer() else f"{value:.6g}"


@tool
def current_time() -> str:
    """Return the current UTC time in ISO format."""
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat(timespec="seconds")
