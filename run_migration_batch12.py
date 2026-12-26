import os, urllib.parse

env_path = os.path.expanduser("~/.config/baobab/backup.env")
if os.path.exists(env_path):
    with open(env_path) as f:
        for line in f:
            if line.startswith("DATABASE_URL="):
                os.environ["DATABASE_URL"] = line.strip().split("=", 1)[1].strip("'\"")

import psycopg

dsn = os.environ["DATABASE_URL"]
parts = urllib.parse.urlsplit(dsn)
query = [(k, v) for k, v in urllib.parse.parse_qsl(parts.query, keep_blank_values=True) if k.lower() != "pgbouncer"]
clean_dsn = urllib.parse.urlunsplit((parts.scheme, parts.netloc, parts.path, urllib.parse.urlencode(query), parts.fragment))

with open("migrate_aiven_batch12.sql") as f:
    sql = f.read()

with psycopg.connect(clean_dsn) as conn:
    with conn.cursor() as cur:
        cur.execute(sql)
        conn.commit()
        print("Migration Batch 12 executed successfully.")
        
        cur.execute("SELECT table_name FROM information_schema.tables WHERE table_name = 'audit_logs'")
        print("Table audit_logs exists:", bool(cur.fetchone()))

        cur.execute("SELECT indexname FROM pg_indexes WHERE indexname IN ('i_audit_created', 'i_audit_actor')")
        indexes = [row[0] for row in cur.fetchall()]
        print("Indexes found:", indexes)

        cur.execute("SELECT column_name FROM information_schema.columns WHERE table_name = 'sessions' AND column_name IN ('ip_mask', 'ua_short', 'created_at')")
        cols = [row[0] for row in cur.fetchall()]
        print("Sessions columns found:", cols)
