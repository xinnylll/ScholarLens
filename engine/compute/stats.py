"""Binomial estimands on independent groups. Rates and differences are fractions."""

from math import erfc, fsum, hypot, isfinite, sqrt
from statistics import NormalDist


def _counts(x, n):
    if type(n) is not int or not 0 < n <= 2**53 - 1 or type(x) is not int or not 0 <= x <= n:
        raise ValueError("Expected integer counts 0 <= successes <= total, with total > 0")


def wilson(x, n, confidence=0.95):
    """Two-sided Wilson score interval, without a continuity correction."""
    _counts(x, n)
    if not 0 < confidence < 1:
        raise ValueError("Invalid confidence level")
    z = NormalDist().inv_cdf((1 + confidence) / 2)
    p = x / n
    # Work with counts to avoid subtracting nearly equal proportions at the limits.
    denom = n + z * z
    middle = (x + z * z / 2) / denom
    half = z * sqrt(x * (1 - p) + z * z / 4) / denom
    return 0.0 if x == 0 else middle - half, 1.0 if x == n else middle + half


def newcombe(x1, n1, x2, n2, confidence=0.95):
    """Newcombe method 10, independent samples. The signed contrast is last minus first."""
    l1, u1 = wilson(x1, n1, confidence)
    l2, u2 = wilson(x2, n2, confidence)
    p, q = x1 / n1, x2 / n2
    delta = q - p
    return delta, delta - hypot(q - l2, u1 - p), delta + hypot(u2 - q, p - l1)


def cochran_armitage(counts):
    """Two-sided score test. Each tuple holds (numeric score, successes, trials).

    Uses the binomial null variance, without a finite-population or continuity
    correction. Center the scores after scaling to avoid squaring large years.
    """
    if len(counts) < 2:
        raise ValueError("Trend requires at least two groups")
    for score, x, n in counts:
        _counts(x, n)
        if type(score) not in (int, float) or not isfinite(score):
            raise ValueError("Trend needs finite numeric scores")
    scores = {row[0] for row in counts}
    if len(scores) != len(counts):
        raise ValueError("Use one row per distinct score")
    total = sum(n for _, _, n in counts)
    successes = sum(x for _, x, _ in counts)
    if successes == 0 or successes == total:
        return None, None
    scale = max(map(abs, scores))
    shifted = [(score / scale, x, n) for score, x, n in counts]
    mean = fsum(score * n for score, _, n in shifted) / total
    variance = fsum(n * (score - mean) ** 2 for score, _, n in shifted)
    if not variance:
        raise ValueError("Scores cannot be separated numerically")
    p, q = successes / total, (total - successes) / total
    numerator = fsum((score - mean) * (x - n * p) for score, x, n in shifted)
    z = numerator / sqrt(p * q * variance)
    return z, erfc(abs(z) / sqrt(2))


def ordered_rows(rows, spec):
    if len(rows) < 2:
        raise ValueError("A comparison needs at least two rows")
    order = spec["order"]
    for row in rows:
        _counts(row[spec["success"]], row[spec["total"]])
        if type(row[order]) not in (float, int) or not isfinite(row[order]):
            raise ValueError("Use a finite numeric order column")
    if len({r[order] for r in rows}) != len(rows):
        raise ValueError("Use one row per distinct score")
    return sorted(range(len(rows)), key=lambda i: rows[i][order])
