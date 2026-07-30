from langchain_core.tools import tool


@tool
def convert_temperature(value: float, from_unit: str, to_unit: str) -> str:
    """Convert a temperature between c, f and k. Example: value=100, from_unit=c, to_unit=f."""
    # TODO: validate the units and the range, convert through celsius, return text and never raise
    raise NotImplementedError
