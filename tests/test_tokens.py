from agentforge.tokens import count_tokens, truncate_to_tokens


def test_count_is_positive_and_monotonic():
    short = count_tokens("hello world")
    longer = count_tokens("hello world " * 50)
    assert 0 < short < longer


def test_truncate_shortens_long_text():
    text = "word " * 500
    out = truncate_to_tokens(text, 20)
    assert len(out) < len(text)
    assert truncate_to_tokens("tiny", 20) == "tiny"
