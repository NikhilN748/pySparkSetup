"""Game registry (FEATURE.md §3.1) — single source of truth for available games.
Adding a game means one entry here plus one page under pages/."""

GAMES = [
    {
        "id": "least-count",
        "displayName": "Least Count",
        "suit": "♣",
        "tagline": "Lowest score holds the table",
        "minPlayers": 2,
        "maxPlayers": 8,
        "defaultPlayers": 4,
        "page": "pages/1_Least_Count.py",
        "available": True,
    },
    {
        "id": "spades",
        "displayName": "Spades",
        "suit": "♠",
        "tagline": "Bid your hand, take your tricks",
        "minPlayers": 2,
        "maxPlayers": 10,
        "defaultPlayers": 5,
        "page": "pages/2_Spades.py",
        "available": True,
    },
]


def game_meta(game_id: str) -> dict:
    return next(g for g in GAMES if g["id"] == game_id)
