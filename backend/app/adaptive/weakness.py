"""Per-category weakness score built on the Glicko-2 learner model."""
from dataclasses import dataclass
from math import exp, log

from backend.app.adaptive.glicko2 import Rating, idle


@dataclass(frozen=True)
class WeaknessConfig:
    w_deficit: float = 0.5
    w_uncertainty: float = 0.2
    w_recency: float = 0.3
    deficit_scale: float = 400.0     # rating points for deficit to saturate
    recency_half_life: float = 7.0   # days
    max_rd: float = 350.0


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def weakness(
    rating: Rating,
    target: float,
    days_since_attempt: int,
    days_since_error: float | None,
    cfg: WeaknessConfig = WeaknessConfig(),
) -> float:
    """Return W in [0, 1]. days_since_error=None means never wrong."""
    current = idle(rating, periods=days_since_attempt)  # RD grows while idle

    deficit = _clamp((target - current.r) / cfg.deficit_scale)
    uncertainty = _clamp(current.rd / cfg.max_rd)
    if days_since_error is None:
        recency = 0.0
    else:
        recency = exp(-log(2) * days_since_error / cfg.recency_half_life)

    return (
        cfg.w_deficit * deficit
        + cfg.w_uncertainty * uncertainty
        + cfg.w_recency * recency
    )