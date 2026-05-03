import sqlite3
conn = sqlite3.connect(r'D:\game ai\backend\ranch.db')
conn.row_factory = sqlite3.Row
sheep = conn.execute('SELECT code, breed, sprite_idx FROM sheep').fetchall()
for s in sheep:
    print(dict(s))
conn.close()
