"""Shared card domain helpers (FEATURE.md §4).

Seating is by entry order; ``drawn_card`` is a placeholder kept only for
backup-file compatibility with the original app's Player shape.
"""
from __future__ import annotations

import uuid

RANKS = ["A", "K", "Q", "J", "10", "9", "8", "7", "6", "5", "4", "3", "2"]
SUITS = ["♠", "♥", "♦", "♣"]  # tie-break order ♠>♥>♦>♣

PLACEHOLDER_CARD = {"rank": "A", "suit": "♠"}


def rank_value(rank: str) -> int:
    # Higher is better; Ace high.
    return len(RANKS) - RANKS.index(rank)


def suit_value(suit: str) -> int:
    return len(SUITS) - SUITS.index(suit)


def is_red_suit(suit: str) -> bool:
    return suit in ("♥", "♦")


def card_label(card: dict) -> str:
    return f"{card['rank']}{card['suit']}"


def uid() -> str:
    return str(uuid.uuid4())


def seat_by_entry_order(names: list[str]) -> list[dict]:
    """Players sit in the order their names were entered; player 1 deals first."""
    return [
        {
            "id": uid(),
            "name": name,
            "drawnCard": dict(PLACEHOLDER_CARD),
            "seatOrder": i + 1,
        }
        for i, name in enumerate(names)
    ]
