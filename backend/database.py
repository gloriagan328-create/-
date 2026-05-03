# SQLite 数据库，零配置，直接用
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), 'ranch.db')


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """第一次运行时建表"""
    conn = get_conn()
    c = conn.cursor()

    # 玩家表
    c.execute('''
        CREATE TABLE IF NOT EXISTS players (
            id        INTEGER PRIMARY KEY AUTOINCREMENT,
            name      TEXT    NOT NULL UNIQUE,
            password_hash TEXT NOT NULL DEFAULT '',
            coins     INTEGER NOT NULL DEFAULT 100,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    ''')

    # 升级旧表：新加字段
    for col_sql in [
        "ALTER TABLE players ADD COLUMN password_hash TEXT NOT NULL DEFAULT ''",
        "ALTER TABLE players ADD COLUMN created_at TEXT NOT NULL DEFAULT (datetime('now'))",
        "ALTER TABLE sheep ADD COLUMN grown_at TEXT",
    ]:
        try:
            c.execute(col_sql)
        except sqlite3.OperationalError:
            pass

    # 羊表
    c.execute('''
        CREATE TABLE IF NOT EXISTS sheep (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            code        TEXT    NOT NULL UNIQUE,
            player_id   INTEGER NOT NULL,
            breed       TEXT    NOT NULL,
            gender      TEXT    NOT NULL,
            grade       TEXT    NOT NULL,
            name        TEXT    NOT NULL,
            age         TEXT    NOT NULL DEFAULT 'adult',
            is_pregnant INTEGER NOT NULL DEFAULT 0,
            born_at     TEXT,
            grown_at    TEXT,
            father_code TEXT,
            mother_code TEXT,
            sprite_idx  INTEGER,
            mood        TEXT    NOT NULL DEFAULT 'happy',
            mood_updated_at TEXT,
            FOREIGN KEY (player_id) REFERENCES players(id)
        )
    ''')

    # 繁殖任务表
    c.execute('''
        CREATE TABLE IF NOT EXISTS breed_tasks (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            player_id    INTEGER NOT NULL,
            father_id    INTEGER NOT NULL,
            mother_id    INTEGER NOT NULL,
            finish_at    TEXT    NOT NULL,
            done         INTEGER NOT NULL DEFAULT 0
        )
    ''')

    # 装饰/设施表
    c.execute('''
        CREATE TABLE IF NOT EXISTS decorations (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            player_id   INTEGER NOT NULL,
            type        TEXT    NOT NULL,
            pos_x       REAL    NOT NULL DEFAULT 0.5,
            pos_y       REAL    NOT NULL DEFAULT 0.5,
            placed_at   TEXT,
            FOREIGN KEY (player_id) REFERENCES players(id)
        )
    ''')

    # 全局元数据表
    c.execute('''
        CREATE TABLE IF NOT EXISTS meta (
            key   TEXT PRIMARY KEY,
            value TEXT
        )
    ''')

    # 认证 token 表
    c.execute('''
        CREATE TABLE IF NOT EXISTS auth_tokens (
            token   TEXT PRIMARY KEY,
            player_id INTEGER NOT NULL,
            expires_at TEXT NOT NULL,
            FOREIGN KEY (player_id) REFERENCES players(id)
        )
    ''')

    # 市场挂牌表
    c.execute('''
        CREATE TABLE IF NOT EXISTS market_listings (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            sheep_id    INTEGER NOT NULL,
            seller_id   INTEGER NOT NULL,
            price       INTEGER NOT NULL,
            listed_at   TEXT    NOT NULL DEFAULT (datetime('now')),
            status      TEXT    NOT NULL DEFAULT 'active',
            FOREIGN KEY (sheep_id) REFERENCES sheep(id),
            FOREIGN KEY (seller_id) REFERENCES players(id)
        )
    ''')

    # 种公服务表
    c.execute('''
        CREATE TABLE IF NOT EXISTS breeding_services (
            id           INTEGER PRIMARY KEY AUTOINCREMENT,
            stud_id      INTEGER NOT NULL,
            stud_code    TEXT    NOT NULL,
            owner_id     INTEGER NOT NULL,
            fee          INTEGER NOT NULL,
            is_active    INTEGER NOT NULL DEFAULT 1,
            created_at   TEXT    NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (stud_id) REFERENCES sheep(id),
            FOREIGN KEY (owner_id) REFERENCES players(id)
        )
    ''')

    # Common query indexes for player ranches, market listings, and breeding jobs.
    c.execute("CREATE INDEX IF NOT EXISTS idx_sheep_player_id ON sheep(player_id)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_sheep_code ON sheep(code)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_breed_tasks_player_done ON breed_tasks(player_id, done)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_market_listings_status ON market_listings(status)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_market_listings_sheep_status ON market_listings(sheep_id, status)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_market_listings_seller_status ON market_listings(seller_id, status)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_breeding_services_active ON breeding_services(is_active)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_auth_tokens_expires_at ON auth_tokens(expires_at)")

    conn.commit()
    conn.close()
    print("[DB] Database initialized")
