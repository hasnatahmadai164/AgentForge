def recall_at_k(retrieved: list[str], relevant: set[str], k: int) -> float:
    if not relevant:
        return 0.0
    return len(set(retrieved[:k]) & relevant) / len(relevant)


def precision_at_k(retrieved: list[str], relevant: set[str], k: int) -> float:
    if k <= 0:
        return 0.0
    return sum(1 for doc in retrieved[:k] if doc in relevant) / k


def mean_reciprocal_rank(runs: list[tuple[list[str], set[str]]]) -> float:
    """runs is a list of (retrieved ids in order, set of relevant ids), one entry per query."""
    if not runs:
        return 0.0
    total = 0.0
    for retrieved, relevant in runs:
        for position, doc in enumerate(retrieved, start=1):
            if doc in relevant:
                total += 1 / position
                break
    return total / len(runs)
