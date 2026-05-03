import sqlite3
conn = sqlite3.connect(r'D:\game ai\backend\ranch.db')
conn.row_factory = sqlite3.Row

# Check all tables
tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name").fetchall()
print("Tables:", [t['name'] for t in tables])

# Check meta table
try:
    meta = conn.execute("SELECT * FROM meta").fetchall()
    print("Meta rows:", [dict(m) for m in meta])
except Exception as e:
    print("Meta error:", e)

# Check sheep table columns
cols = conn.execute("PRAGMA table_info(sheep)").fetchall()
print("Sheep cols:", [c['name'] for c in cols])

conn.close()
