"""Glicko-2 (Glickman, 2013). Ratings stored on the familiar Glicko scale."""
from dataclasses import dataclass
from math import exp, log, pi, sqrt

SCALE = 173.7178
EPS = 1e-6


@dataclass(frozen=True)
class Rating:
    r: float = 1500.0      # rating
    rd: float = 350.0      # rating deviation (uncertainty)
    sigma: float = 0.06    # volatility


def _g(phi: float) -> float:
    return 1.0 / sqrt(1.0 + 3.0 * phi**2 / pi**2)


def _E(mu: float, mu_j: float, phi_j: float) -> float:
    return 1.0 / (1.0 + exp(-_g(phi_j) * (mu - mu_j)))


def expected_score(player: Rating, opp: Rating) -> float:
    """P(player wins/answers correctly) against opp."""
    mu, mu_j = (player.r - 1500) / SCALE, (opp.r - 1500) / SCALE
    return _E(mu, mu_j, opp.rd / SCALE)


def idle(player: Rating, periods: int = 1) -> Rating:
    """No games in a period: uncertainty grows, rating unchanged."""
    phi = player.rd / SCALE
    for _ in range(periods):
        phi = sqrt(phi**2 + player.sigma**2)
    return Rating(player.r, min(phi * SCALE, 350.0), player.sigma)


def update(player: Rating, results: list[tuple[Rating, float]], tau: float = 0.5) -> Rating:
    """One rating period. results = [(opponent_rating, score)], score in {0, 1}."""
    if not results:
        return idle(player)

    mu = (player.r - 1500) / SCALE
    phi = player.rd / SCALE
    sigma = player.sigma

    # Step 3: estimated variance v
    v_inv = 0.0
    for opp, _ in results:
        mu_j, phi_j = (opp.r - 1500) / SCALE, opp.rd / SCALE
        e = _E(mu, mu_j, phi_j)
        v_inv += _g(phi_j) ** 2 * e * (1 - e)
    v = 1.0 / v_inv

    # Step 4: improvement delta
    s = 0.0
    for opp, score in results:
        mu_j, phi_j = (opp.r - 1500) / SCALE, opp.rd / SCALE
        s += _g(phi_j) * (score - _E(mu, mu_j, phi_j))
    delta = v * s

    # Step 5: new volatility (Illinois algorithm)
    a = log(sigma**2)

    def f(x: float) -> float:
        ex = exp(x)
        return (ex * (delta**2 - phi**2 - v - ex)) / (2 * (phi**2 + v + ex) ** 2) - (x - a) / tau**2

    A = a
    if delta**2 > phi**2 + v:
        B = log(delta**2 - phi**2 - v)
    else:
        k = 1
        while f(a - k * tau) < 0:
            k += 1
        B = a - k * tau
    fA, fB = f(A), f(B)
    while abs(B - A) > EPS:
        C = A + (A - B) * fA / (fB - fA)
        fC = f(C)
        if fC * fB <= 0:
            A, fA = B, fB
        else:
            fA /= 2
        B, fB = C, fC
    new_sigma = exp(A / 2)

    # Steps 6-7: new deviation and rating
    phi_star = sqrt(phi**2 + new_sigma**2)
    new_phi = 1.0 / sqrt(1.0 / phi_star**2 + 1.0 / v)
    new_mu = mu + new_phi**2 * s

    return Rating(new_mu * SCALE + 1500, new_phi * SCALE, new_sigma)