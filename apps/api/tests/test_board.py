from collections import Counter

import pytest

from app.domain.board import SEAT_COUNT, Seat, all_seats, seat


def test_legend_is_seat_one() -> None:
    assert seat(1) == Seat(index=1, role="legend", branch="centre", tier=0, position=1, of=1)


def test_guides_split_left_and_right() -> None:
    assert seat(2) == Seat(index=2, role="guide", branch="left", tier=1, position=1, of=1)
    assert seat(3) == Seat(index=3, role="guide", branch="right", tier=1, position=1, of=1)


def test_builders_sit_under_their_guide() -> None:
    assert seat(4) == Seat(index=4, role="builder", branch="left", tier=2, position=1, of=2)
    assert seat(5) == Seat(index=5, role="builder", branch="left", tier=2, position=2, of=2)
    assert seat(6) == Seat(index=6, role="builder", branch="right", tier=2, position=1, of=2)
    assert seat(7) == Seat(index=7, role="builder", branch="right", tier=2, position=2, of=2)


def test_sparks_are_four_per_branch() -> None:
    assert seat(8) == Seat(index=8, role="spark", branch="left", tier=3, position=1, of=4)
    assert seat(11) == Seat(index=11, role="spark", branch="left", tier=3, position=4, of=4)
    assert seat(12) == Seat(index=12, role="spark", branch="right", tier=3, position=1, of=4)
    assert seat(15).position == 4


@pytest.mark.parametrize("bad", [0, -1, 16, 100])
def test_out_of_range_seats_are_rejected(bad: int) -> None:
    with pytest.raises(ValueError, match="1 and 15"):
        seat(bad)


def test_board_has_exactly_fifteen_seats_in_the_agreed_hierarchy() -> None:
    seats = all_seats()
    assert SEAT_COUNT == 15
    assert [s.index for s in seats] == list(range(1, 16))
    assert Counter(s.role for s in seats) == {"legend": 1, "guide": 2, "builder": 4, "spark": 8}


def test_each_side_is_grouped_under_its_guide() -> None:
    left = [s.index for s in all_seats() if s.branch == "left"]
    right = [s.index for s in all_seats() if s.branch == "right"]
    assert left == [2, 4, 5, 8, 9, 10, 11]
    assert right == [3, 6, 7, 12, 13, 14, 15]
