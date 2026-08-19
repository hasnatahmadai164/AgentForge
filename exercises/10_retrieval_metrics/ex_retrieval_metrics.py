def recall_at_k(retrieved: list[str], relevant: set[str], k: int) -> float:
    # TODO
    raise NotImplementedError


def precision_at_k(retrieved: list[str], relevant: set[str], k: int) -> float:
    # TODO
    raise NotImplementedError


def mean_reciprocal_rank(runs: list[tuple[list[str], set[str]]]) -> float:
    """runs is a list of (retrieved ids in order, set of relevant ids), one entry per query."""
    # TODO
    raise NotImplementedError
