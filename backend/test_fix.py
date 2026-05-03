"""Safe smoke test for assigning missing sprite indexes.

This mirrors the repair logic with an in-memory database and does not mutate
the real ranch.db file.
"""

import random
import sqlite3

SPRITE_TOTAL = 192


def main():
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    conn.executescript(
        """
        CREATE TABLE sheep (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            player_id INTEGER NOT NULL,
            code TEXT NOT NULL,
            sprite_idx INTEGER
        );
        INSERT INTO sheep (player_id, code, sprite_idx) VALUES
            (1, 'A', NULL),
            (1, 'B', -1),
            (1, 'C', 999),
            (1, 'D', 4);
        """
    )

    invalid_rows = conn.execute(
        "SELECT id FROM sheep WHERE player_id = 1 AND (sprite_idx IS NULL OR sprite_idx < 0 OR sprite_idx >= ?)",
        (SPRITE_TOTAL,),
    ).fetchall()
    for row in invalid_rows:
        conn.execute(
            "UPDATE sheep SET sprite_idx = ? WHERE id = ?",
            (random.randint(0, SPRITE_TOTAL - 1), row["id"]),
        )
    conn.commit()

    remaining = conn.execute(
        "SELECT COUNT(*) AS c FROM sheep WHERE sprite_idx IS NULL OR sprite_idx < 0 OR sprite_idx >= ?",
        (SPRITE_TOTAL,),
    ).fetchone()["c"]
    assert remaining == 0, remaining

    conn.close()
    print("sprite repair smoke test OK")


if __name__ == "__main__":
    main()
