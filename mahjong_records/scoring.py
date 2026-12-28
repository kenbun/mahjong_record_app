from decimal import Decimal, ROUND_HALF_UP


def calculate_results(scores, mode="normal", uma_small=10, uma_large=30, oka=20):
    """Return seat-order (rank, points) pairs for four validated raw scores."""
    bonuses = (uma_large + oka, uma_small, -uma_small, -uma_large)
    target = 25000 + oka * 250
    for score in scores:
        start = sum(other > score for other in scores)
        count = scores.count(score)
        # Preserve the existing integer split for tied places.
        bonus = sum(bonuses[start:start + count]) // count
        points = Decimal(score - target) / 1000 + bonus
        if mode == "half":
            points /= 2
        yield start + 1, float(points.quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
