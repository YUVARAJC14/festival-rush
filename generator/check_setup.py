from db import get_conn

conn = get_conn()
cur = conn.cursor()

cur.execute("SELECT current_database();")
print("Connected to:", cur.fetchone()[0])

cur.execute("""
    SELECT table_name FROM information_schema.tables
    WHERE table_schema = 'public' ORDER BY table_name;
""")
tables = [row[0] for row in cur.fetchall()]
print(f"{len(tables)} tables found:", tables)

conn.close()