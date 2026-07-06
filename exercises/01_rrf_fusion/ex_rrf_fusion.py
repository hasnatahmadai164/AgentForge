def reciprocal_rank_fusion(rankings: list[list[str]], k: int = 60) -> list[str]:
    """Merge several ranked lists of document ids into one ranked list."""
    # TODO: score every id with 1 / (k + rank), add the scores, sort best first
    raise NotImplementedError
