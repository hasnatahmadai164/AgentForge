import pytest
from ex_chunk_splitter import split_text


def test_short_text_is_one_chunk():
    assert split_text("hello", 10, 2) == ["hello"]


def test_chunks_overlap():
    assert split_text("abcdefghij", 4, 1) == ["abcd", "defg", "ghij"]


def test_no_overlap():
    assert split_text("abcdefgh", 4, 0) == ["abcd", "efgh"]


def test_no_chunk_is_only_overlap():
    chunks = split_text("abcdefg", 4, 2)
    assert chunks == ["abcd", "cdef", "efg"]
    assert all(len(c) > 2 for c in chunks)


def test_joining_without_overlap_gives_back_the_text():
    text = "the quick brown fox jumps over the lazy dog"
    chunks = split_text(text, 10, 3)
    rebuilt = chunks[0] + "".join(c[3:] for c in chunks[1:])
    assert rebuilt == text


def test_empty_text():
    assert split_text("", 5, 1) == []


@pytest.mark.parametrize(("size", "overlap"), [(0, 0), (-1, 0), (5, -1), (5, 5), (5, 9)])
def test_bad_numbers(size, overlap):
    with pytest.raises(ValueError):
        split_text("some text", size, overlap)
