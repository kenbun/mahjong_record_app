BONUSES = (50, 10, -10, -30)


def calculate_results(scores):
    """Return seat-order (rank, points) pairs for four validated raw scores."""
    for score in scores:
        start = sum(other > score for other in scores)
        count = scores.count(score)
        bonus = sum(BONUSES[start:start + count]) // count
        yield start + 1, (score - 30000) / 1000 + bonus
