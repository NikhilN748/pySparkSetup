"""Seat ordering and per-round turn rotation (FEATURE.md §4)."""
from __future__ import annotations


def by_seat(players: list[dict]) -> list[dict]:
    return sorted(players, key=lambda p: p["seatOrder"])


def seat_rotation(players: list[dict], round_number: int) -> list[dict]:
    """Turn order for a 1-based round: seat 1 deals, so round 1 starts at seat 2,
    round 2 at seat 3, wrapping (start index = round_number % n)."""
    seated = by_seat(players)
    n = len(seated)
    if n == 0:
        return []
    start = round_number % n
    return seated[start:] + seated[:start]
