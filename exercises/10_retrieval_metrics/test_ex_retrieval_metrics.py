import pytest
from ex_retrieval_metrics import mean_reciprocal_rank, precision_at_k, recall_at_k


def test_recall():
    assert recall_at_k(["a", "b", "c"], {"a", "c", "z"}, 3) == pytest.approx(2 / 3)
    assert recall_at_k(["a", "b", "c"], {"a", "c", "z"}, 1) == pytest.approx(1 / 3)
    assert recall_at_k(["x"], {"a"}, 5) == 0.0


def test_recall_with_nothing_relevant_is_zero_not_an_error():
    assert recall_at_k(["a"], set(), 3) == 0.0


def test_precision():
    assert precision_at_k(["a", "b", "c", "d"], {"a", "c"}, 4) == 0.5
    assert precision_at_k(["a", "b"], {"a"}, 1) == 1.0


def test_precision_divides_by_k_even_when_fewer_results():
    assert precision_at_k(["a"], {"a"}, 4) == 0.25


def test_precision_with_bad_k():
    assert precision_at_k(["a"], {"a"}, 0) == 0.0


def test_mrr():
    runs = [(["x", "a", "y"], {"a"}), (["b", "x"], {"b"}), (["x", "y", "z"], {"q"})]
    assert mean_reciprocal_rank(runs) == pytest.approx((1 / 2 + 1 + 0) / 3)


def test_mrr_uses_only_the_first_relevant_hit():
    assert mean_reciprocal_rank([(["x", "a", "b"], {"a", "b"})]) == 0.5


def test_mrr_empty():
    assert mean_reciprocal_rank([]) == 0.0
