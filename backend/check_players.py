import sqlite3, sys
conn = sqlite3.connect(r'D:\game ai\backend\ranch.db')
conn.row_factory = sqlite3.Row
players = conn.execute('SELECT id, name, coins FROM players').fetchall()
for p in players:
    print(p['id'], p['name'].encode('gbk').decode('utf-8', errors='replace'), p['coins'])
conn.close()
