import pytest

from agentforge.utils.json_utils import extract_json


def test_plain_json():
    assert extract_json('{"a": 1}') == {"a": 1}


def test_fenced_block():
    assert extract_json('here you go\n```json\n{"a": [1, 2]}\n```\nbye') == {"a": [1, 2]}


def test_embedded_with_braces_in_strings():
    text = 'result -> {"msg": "use {x} here", "n": 2} thanks'
    assert extract_json(text) == {"msg": "use {x} here", "n": 2}


def test_array():
    assert extract_json("items: [1, 2, 3]") == [1, 2, 3]


def test_no_json_raises():
    with pytest.raises(ValueError):
        extract_json("nothing to see")


def test_cosine():
    from agentforge.utils.vectors import cosine

    assert cosine([1, 0], [1, 0]) == 1.0
    assert cosine([1, 0], [0, 1]) == 0.0
    assert cosine([0, 0], [1, 1]) == 0.0
