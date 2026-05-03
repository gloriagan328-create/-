import random, os, sqlite3

GRADES = ['A1', 'A2', 'B1', 'B2', 'C1']
GRADE_WEIGHTS = [0.05, 0.10, 0.25, 0.40, 0.20]

GRADE_MULT = {
    'A1': 2.0,
    'A2': 1.6,
    'B1': 1.2,
    'B2': 1.0,
    'C1': 0.7
}

BREEDS = {
    'white': {'name': '白绵羊', 'base_price': 80,  'sell_base': 120},
    'black': {'name': '黑山羊', 'base_price': 150, 'sell_base': 220},
}

_DB_PATH = os.path.join(os.path.dirname(__file__), 'ranch.db')


def _open_db():
    return sqlite3.connect(_DB_PATH, timeout=10)


def _get_counter_raw(conn) -> int:
    """Load counter from DB connection, initializing if needed."""
    row = conn.execute(
        "SELECT value FROM meta WHERE key = 'sheep_counter'"
    ).fetchone()
    if row:
        return int(row["value"])
    # seed from existing max sheep id to avoid collisions on first run
    max_id_row = conn.execute(
        "SELECT MAX(CAST(SUBSTR(code, 8, 4) AS INTEGER)) as m FROM sheep"
    ).fetchone()
    return int(max_id_row["m"] or 0)


def _next_id() -> str:
    """Atomically read-increment-write the counter under an exclusive transaction.
    Uses a single DB connection for efficiency."""
    conn = _open_db()
    conn.row_factory = sqlite3.Row
    conn.execute("BEGIN IMMEDIATE")
    try:
        val = _get_counter_raw(conn)
        new_val = val + 1
        conn.execute(
            "INSERT OR REPLACE INTO meta (key, value) VALUES ('sheep_counter', ?)",
            (new_val,)
        )
        conn.commit()
        return str(new_val).zfill(4)
    finally:
        conn.close()


def next_id() -> str:
    return _next_id()


def random_grade() -> str:
    return random.choices(GRADES, weights=GRADE_WEIGHTS, k=1)[0]


def inherit_grade(g1: str, g2: str) -> str:
    i1, i2 = GRADES.index(g1), GRADES.index(g2)
    base = round((i1 + i2) / 2)
    roll = random.random()
    if roll < 0.10:
        base = max(0, base - 1)
    elif roll < 0.20:
        base = min(4, base + 1)
    return GRADES[base]


def generate_code(gender: str, breed: str, grade: str) -> str:
    g = 'M' if gender == 'male' else 'F'
    b = 'WH' if breed == 'white' else 'BK'
    return f"SHEEP-{g}-{next_id()}-{b}-{grade}"


def calc_sell_price(breed: str, grade: str) -> int:
    base = BREEDS[breed]['sell_base']
    mult = GRADE_MULT[grade]
    market = random.uniform(0.9, 1.2)
    return int(base * mult * market)