import pytest
from ex_safe_calculator import safe_eval


@pytest.mark.parametrize(
    ("expr", "value"),
    [
        ("1 + 2", 3),
        ("2 * (3 + 4)", 14),
        ("10 / 4", 2.5),
        ("7 // 2", 3),
        ("7 % 4", 3),
        ("2 ** 10", 1024),
        ("-5 + 2", -3),
        ("--3", 3),
        (" 4 ", 4),
        ("1.5 * 2", 3.0),
    ],
)
def test_arithmetic(expr, value):
    assert safe_eval(expr) == value


@pytest.mark.parametrize(
    "expr",
    [
        "__import__('os').system('ls')",
        "open('/etc/passwd')",
        "x + 1",
        "'a' * 3",
        "(1).real",
        "[1, 2]",
        "1 if True else 2",
        "lambda: 1",
        "True + 1",
    ],
)
def test_anything_else_is_refused(expr):
    with pytest.raises(ValueError):
        safe_eval(expr)


def test_division_by_zero_is_a_value_error():
    with pytest.raises(ValueError):
        safe_eval("1 / 0")
    with pytest.raises(ValueError):
        safe_eval("5 % 0")


def test_huge_exponents_are_refused():
    with pytest.raises(ValueError):
        safe_eval("9 ** 9 ** 9")


def test_syntax_errors_are_value_errors():
    with pytest.raises(ValueError):
        safe_eval("2 +")
