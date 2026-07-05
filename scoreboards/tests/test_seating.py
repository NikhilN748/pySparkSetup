from lib.cards import seat_by_entry_order
from lib.seating import by_seat, seat_rotation


def players(n):
    return seat_by_entry_order([f"P{i + 1}" for i in range(n)])


def names(ps):
    return [p["name"] for p in ps]


def test_seat_by_entry_order_assigns_sequential_seats():
    ps = players(4)
    assert [p["seatOrder"] for p in ps] == [1, 2, 3, 4]
    assert len({p["id"] for p in ps}) == 4


def test_round_1_starts_at_seat_2():
    ps = players(4)
    assert names(seat_rotation(ps, 1)) == ["P2", "P3", "P4", "P1"]


def test_round_n_starts_at_seat_n_plus_1_wrapping():
    ps = players(4)
    assert names(seat_rotation(ps, 3)) == ["P4", "P1", "P2", "P3"]
    assert names(seat_rotation(ps, 4)) == ["P1", "P2", "P3", "P4"]
    assert names(seat_rotation(ps, 5)) == ["P2", "P3", "P4", "P1"]


def test_by_seat_sorts_stably():
    ps = list(reversed(players(3)))
    assert names(by_seat(ps)) == ["P1", "P2", "P3"]


def test_rotation_empty():
    assert seat_rotation([], 1) == []
