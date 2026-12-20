"""Global relaxation of a multiset of Fibonacci shell indices."""
from collections import Counter

from euclid.algebra.schedule import fire, redexes
from euclid.algebra.zeckendorf import SHELL_LO, value


def settle(shells):
    """Split the lowest duplicate first, otherwise carry the highest pair.

    Input repeats are deposits, not set membership. Counts describe this
    schedule only. The result uses F(2) for a low-end F(1) deposit.
    """
    state = Counter()
    for k in shells:
        if type(k) is not int or k < SHELL_LO:
            raise ValueError("expected integer shell indices >= 2")
        state[k] += 1
    counts = {"R1": 0, "R3": 0}
    while True:
        # redexes lists ascending R3 sites followed by ascending R1 sites.
        sites = redexes(state)
        if not sites:
            break
        rule, k = sites[0] if sites[0][0] == "R3" else sites[-1]
        state, _ = fire(state, rule, k)
        counts[rule] += 1
    return dict(shells=sorted(state), f_value=value(state),
                carries=counts["R1"], splits=counts["R3"])
