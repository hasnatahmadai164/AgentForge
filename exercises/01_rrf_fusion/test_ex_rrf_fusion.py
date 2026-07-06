from ex_rrf_fusion import reciprocal_rank_fusion


def test_single_list_keeps_its_order():
    assert reciprocal_rank_fusion([["a", "b", "c"]]) == ["a", "b", "c"]


def test_documents_in_both_lists_rise():
    merged = reciprocal_rank_fusion([["a", "b", "c"], ["c", "d", "a"]])
    assert merged[:2] == ["a", "c"]
    assert set(merged) == {"a", "b", "c", "d"}


def test_scores_use_the_formula():
    # two lists, doc x is first in one and second in the other
    merged = reciprocal_rank_fusion([["x", "y"], ["z", "x"]], k=10)
    assert merged[0] == "x"  # 1/11 + 1/12 beats 1/11 for z


def test_ties_keep_first_seen_order():
    assert reciprocal_rank_fusion([["a"], ["b"]]) == ["a", "b"]


def test_empty_input():
    assert reciprocal_rank_fusion([]) == []
    assert reciprocal_rank_fusion([[], []]) == []


def test_smaller_k_makes_top_ranks_matter_more():
    lists = [["a", "b"], ["b", "c", "d", "e", "f", "g", "a"]]
    assert reciprocal_rank_fusion(lists, k=1)[0] == "b"
