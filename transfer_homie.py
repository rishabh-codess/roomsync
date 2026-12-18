import os
import hashlib
import django
import psycopg
from psycopg import sql
from django.core.management import call_command
from django.db import connection, transaction

source = os.environ["DATABASE_URL"]
os.environ["DATABASE_URL"] = os.environ["HOMIE_NEON_TARGET"]
django.setup()


def tables(cursor):
    cursor.execute("SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")
    return [name for name, in cursor.fetchall()]


def digest(cursor, table):
    cursor.execute(sql.SQL('SELECT to_jsonb(t)::text FROM {} t ORDER BY to_jsonb(t)::text COLLATE "C"').format(sql.Identifier(table)))
    data = hashlib.sha256()
    for row, in cursor:
        data.update(row.encode() + b"\n")
    return cursor.rowcount, data.digest()


with psycopg.connect(source) as origin, transaction.atomic():
    src = origin.cursor()
    src.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
    src.execute("SET TIME ZONE 'UTC'")
    dst = connection.cursor()
    dst.execute("SET TIME ZONE 'UTC'")
    names = tables(src)
    if not {"accounts_user", "listings_roomlisting", "django_migrations"} <= set(names):
        raise RuntimeError("Unexpected source database")
    empty = not tables(dst)
    if empty:
        call_command("migrate", interactive=False, verbosity=0)
    if tables(dst) != names:
        raise RuntimeError("Destination tables differ")
    if empty:
        dst.execute("SET CONSTRAINTS ALL IMMEDIATE")
        dst.execute(sql.SQL("TRUNCATE {}").format(sql.SQL(", ").join(map(sql.Identifier, names))))
        dst.execute("SET CONSTRAINTS ALL DEFERRED")
        for name in names:
            table = sql.Identifier(name)
            src.execute(sql.SQL("SELECT * FROM {} LIMIT 0").format(table))
            has_id = any(c.name == "id" for c in src.description)
            columns = sql.SQL(", ").join(sql.Identifier(c.name) for c in src.description)
            with src.copy(sql.SQL("COPY {} ({}) TO STDOUT").format(table, columns)) as reader:
                with dst.cursor.copy(sql.SQL("COPY {} ({}) FROM STDIN").format(table, columns)) as writer:
                    for block in reader:
                        writer.write(block)
            if not has_id:
                continue
            src.execute("SELECT pg_get_serial_sequence(%s, 'id')", (name,))
            sequence = src.fetchone()[0]
            if sequence:
                src.execute(sql.SQL("SELECT last_value, is_called FROM {}").format(sql.Identifier(*sequence.split("."))))
                value, called = src.fetchone()
                dst.execute("SELECT setval(pg_get_serial_sequence(%s, 'id'), %s, %s)", (name, value, called))
        dst.execute("SET CONSTRAINTS ALL IMMEDIATE")
    for name in names:
        expected = digest(src, name)
        if digest(dst, name) != expected:
            raise RuntimeError("Row verification failed for " + name)
        print("Verified", name, expected[0], flush=True)
print("HOMIE transfer committed", flush=True)
