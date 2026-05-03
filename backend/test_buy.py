"""Safe smoke test for the buy-sheep rules.

This script intentionally uses an in-memory SQLite database. It does not touch
the real ranch.db file.
"""

import sqlite3

PRICE = 80
MAX_SHEEP = 10


def setup_db():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE players (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            coins INTEGER NOT NULL DEFAULT 100
        );
        CREATE TABLE sheep (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            code TEXT NOT NULL UNIQUE,
            player_id INTEGER NOT NULL
        );
        """
    )
    return conn


def can_buy(conn, player_name):
    player = conn.execute(
        "SELECT * FROM players WHERE name = ?", (player_name,)
    ).fetchone()
    if not player:
        return False, "missing player"
    if player["coins"] < PRICE:
        return False, "not enough coins"
    sheep_count = conn.execute(
        "SELECT COUNT(*) AS c FROM sheep WHERE player_id = ?", (player["id"],)
    ).fetchone()["c"]
    if sheep_count >= MAX_SHEEP:
        return False, "ranch full"
    return True, "ok"


def main():
    conn = setup_db()
    conn.execute("INSERT INTO players (name, coins) VALUES (?, ?)", ("buyer", 100))
    ok, reason = can_buy(conn, "buyer")
    assert ok, reason

    conn.execute("UPDATE players SET coins = 20 WHERE name = ?", ("buyer",))
    ok, reason = can_buy(conn, "buyer")
    assert not ok and reason == "not enough coins"

    conn.execute("UPDATE players SET coins = 1000 WHERE name = ?", ("buyer",))
    for i in range(MAX_SHEEP):
        conn.execute(
            "INSERT INTO sheep (code, player_id) VALUES (?, 1)",
            (f"TEST-{i:04d}",),
        )
    ok, reason = can_buy(conn, "buyer")
    assert not ok and reason == "ranch full"

    conn.close()
    print("buy rules smoke test OK")


if __name__ == "__main__":
    main()
