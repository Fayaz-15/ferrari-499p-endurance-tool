import sqlite3, glob
db_files = glob.glob("**/*.db", recursive=True) + glob.glob("*.db")
print("DB files found:", db_files)
for db in db_files:
    print("--- " + db + " ---")
    conn = sqlite3.connect(db)
    cur = conn.cursor()
    tables = cur.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
    print("Tables:", tables)
    for t in tables:
        count = cur.execute("SELECT COUNT(*) FROM " + t[0]).fetchone()[0]
        print("  " + t[0] + ": " + str(count) + " rows")
    try:
        r = cur.execute("SELECT driver_number, COUNT(*) FROM laps GROUP BY driver_number").fetchall()
        print("Laps per driver:", str(r))
    except Exception as e:
        print("Error:", e)
    conn.close()
