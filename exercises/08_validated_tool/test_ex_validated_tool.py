import pytest
from ex_validated_tool import convert_temperature


def call(value, src, dst):
    return convert_temperature.invoke({"value": value, "from_unit": src, "to_unit": dst})


@pytest.mark.parametrize(
    ("value", "src", "dst", "expected"),
    [
        (100, "c", "f", "212.0 F"),
        (32, "f", "c", "0.0 C"),
        (0, "c", "k", "273.15 K"),
        (98.6, "F", "C", "37.0 C"),
        (300, " K ", "c", "26.85 C"),
        (5, "c", "c", "5.0 C"),
    ],
)
def test_conversions(value, src, dst, expected):
    assert call(value, src, dst) == expected


def test_unknown_unit_is_an_error_message_not_an_exception():
    assert call(1, "x", "c").startswith("error:") and "x" in call(1, "x", "c")
    assert call(1, "c", "rankine").startswith("error:")


def test_below_absolute_zero():
    assert call(-300, "c", "f") == "error: that is colder than absolute zero"
    assert call(-1, "k", "c").startswith("error:")


def test_it_is_a_real_tool_with_a_description():
    assert convert_temperature.name == "convert_temperature"
    assert "temperature" in convert_temperature.description.lower()
    assert set(convert_temperature.args) == {"value", "from_unit", "to_unit"}
