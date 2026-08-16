import pytest
from ex_json_extraction import extract_json


def test_plain_json():
    assert extract_json('{"a": 1}') == {"a": 1}


def test_fenced_block():
    assert extract_json('Sure!\n```json\n{"city": "Lima"}\n```\nHope that helps.') == {"city": "Lima"}


def test_fence_without_language():
    assert extract_json('```\n{"x": [1, 2]}\n```') == {"x": [1, 2]}


def test_json_inside_prose():
    assert extract_json('The answer is {"ok": true, "n": 3} as requested.') == {"ok": True, "n": 3}


def test_nested_objects():
    assert extract_json('{"a": {"b": {"c": 1}}, "d": 2}') == {"a": {"b": {"c": 1}}, "d": 2}


def test_braces_inside_strings_do_not_confuse_the_scanner():
    assert extract_json('result: {"text": "use { and } carefully", "n": 1}') == {
        "text": "use { and } carefully",
        "n": 1,
    }


def test_escaped_quotes():
    assert extract_json(r'{"quote": "she said \"hi {\""}') == {"quote": 'she said "hi {"'}


def test_skips_a_broken_first_candidate():
    assert extract_json('draft {not json} final {"ok": 1}') == {"ok": 1}


@pytest.mark.parametrize("text", ["", "no json here", "[1, 2, 3]", '{"unclosed": 1', "42"])
def test_nothing_found(text):
    with pytest.raises(ValueError):
        extract_json(text)
