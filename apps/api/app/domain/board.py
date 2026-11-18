"""The 15-seat board (PRD §7).

Seats use a heap layout: seat 1 is the Legend, and the seats directly below
seat *i* are 2*i* and 2*i* + 1. That gives:

    tier 0   1                      Legend
    tier 1   2 | 3                  Guides  (left | right)
    tier 2   4 5 | 6 7              Builders
    tier 3   8 9 10 11 | 12 13 14 15  Sparks
"""

from dataclasses import dataclass
from typing import Final, Literal

SEAT_COUNT: Final = 15

type Role = Literal["legend", "guide", "builder", "spark"]
type Branch = Literal["centre", "left", "right"]

_ROLE_BY_TIER: Final[tuple[Role, ...]] = ("legend", "guide", "builder", "spark")


@dataclass(frozen=True, slots=True)
class Seat:
    index: int
    role: Role
    branch: Branch
    tier: int
    position: int
    """1-based position within this seat's branch and tier."""
    of: int
    """Number of seats in this seat's branch and tier."""


def seat(index: int) -> Seat:
    """Describe a seat by its index (1-15)."""
    if not 1 <= index <= SEAT_COUNT:
        raise ValueError(f"Seat index must be between 1 and 15, got {index}")

    tier = index.bit_length() - 1
    role = _ROLE_BY_TIER[tier]
    if tier == 0:
        return Seat(index=index, role=role, branch="centre", tier=0, position=1, of=1)

    tier_start = 1 << tier
    per_branch = tier_start >> 1
    offset = index - tier_start
    branch: Branch = "left" if offset < per_branch else "right"
    position = offset % per_branch + 1
    return Seat(index=index, role=role, branch=branch, tier=tier, position=position, of=per_branch)


def all_seats() -> tuple[Seat, ...]:
    """Every seat on the board, in index order."""
    return tuple(seat(i) for i in range(1, SEAT_COUNT + 1))
