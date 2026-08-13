from langchain_core.tools import tool

UNITS = {"c", "f", "k"}


@tool
def convert_temperature(value: float, from_unit: str, to_unit: str) -> str:
    """Convert a temperature between c, f and k. Example: value=100, from_unit=c, to_unit=f."""
    src, dst = from_unit.strip().lower(), to_unit.strip().lower()
    for unit in (src, dst):
        if unit not in UNITS:
            return f"error: unknown unit {unit}, use c, f or k"
    celsius = {"c": value, "f": (value - 32) * 5 / 9, "k": value - 273.15}[src]
    if celsius < -273.15:
        return "error: that is colder than absolute zero"
    out = {"c": celsius, "f": celsius * 9 / 5 + 32, "k": celsius + 273.15}[dst]
    return f"{round(out, 2)} {dst.upper()}"
