import os
import secrets
import shutil
import socket
import subprocess
import tempfile
from contextlib import contextmanager
from pathlib import Path

import psycopg
from psycopg import sql
from psycopg.rows import dict_row

SQL_FOLDER = Path(__file__).resolve().parents[1] / "sql"

SEARCH_QUERIES = {
    "plain": "SELECT order_id, code FROM orders_plain WHERE code = %s",
    "det": (
        "SELECT order_id, cyphered_code FROM orders_det "
        "WHERE cyphered_code = %s"
    ),
    "rand": "SELECT order_id, cyphered_code, rand_key FROM orders_rand",
    "tag": (
        "SELECT order_id, cyphered_code, rand_key FROM orders_tag "
        "WHERE tag = %s"
    ),
}

ORDER_PREVIEW_QUERY = """
SELECT plain.order_id, plain.code,
       LEFT(ENCODE(det.cyphered_code, 'hex'), 12) AS deterministic_ct,
       LEFT(ENCODE(rand.cyphered_code, 'hex'), 12) AS random_ct,
       LEFT(ENCODE(tag.cyphered_code, 'hex'), 12) AS tagged_ct,
       LEFT(ENCODE(tag.tag, 'hex'), 12) AS hmac_token
FROM orders_plain plain
JOIN orders_det det USING (order_id)
JOIN orders_rand rand USING (order_id)
JOIN orders_tag tag USING (order_id)
WHERE plain.order_id IN (101, 102, 103)
ORDER BY plain.order_id
"""

COPY_COLUMN_TYPES = {
    "plain": ["int4", "text"],
    "det": ["int4", "bytea"],
    "rand": ["int4", "bytea", "bytea"],
    "tag": ["int4", "bytea", "bytea", "bytea"],
}


def read_sql_file(filename):
    return (SQL_FOLDER / filename).read_text(encoding="utf-8")


def fetch_statistics(connection, filename):
    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(read_sql_file(filename))
        return cursor.fetchall()


def fetch_table_sizes(connection):
    return fetch_statistics(connection, "03_storage.sql")


def fetch_value_frequencies(connection):
    return fetch_statistics(connection, "04_frequency.sql")


def create_order_tables(connection):
    connection.execute(read_sql_file("01_schema.sql"))


def read_postgres_settings(connection):
    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute("""
            SELECT current_setting('server_version') AS postgres,
                   current_setting('shared_buffers') AS shared_buffers,
                   current_setting('work_mem') AS work_mem,
                   CAST(current_setting('block_size') AS int) AS block_size
        """)
        return cursor.fetchone()


def clear_order_tables(connection):
    connection.execute(
        "TRUNCATE orders_plain, orders_det, orders_rand, orders_tag"
    )


def insert_orders(connection, encryption, method, orders):
    command = f"COPY orders_{method} FROM STDIN (FORMAT BINARY)"
    with connection.cursor() as cursor, cursor.copy(command) as stream:
        stream.set_types(COPY_COLUMN_TYPES[method])
        for order_id, code in orders:
            row = encryption.prepare_order_for_storage(method, order_id, code)
            stream.write_row(row)


def update_table_statistics(connection):
    connection.execute(read_sql_file("02_analyze.sql"))


def fetch_order_preview(connection):
    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(ORDER_PREVIEW_QUERY)
        return cursor.fetchall()


def search_orders_by_code(connection, encryption, method, code):
    parameters = encryption.prepare_search_parameters(method, code)
    with connection.cursor(binary=True) as cursor:
        cursor.execute(SEARCH_QUERIES[method], parameters)
        order_ids = encryption.find_matching_order_ids(method, code, cursor)
        return {"order_ids": order_ids, "fetched": cursor.rowcount}


def explain_search_query(connection, encryption, method, code):
    query = "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + SEARCH_QUERIES[method]
    parameters = encryption.prepare_search_parameters(method, code)
    row = connection.execute(query, parameters).fetchone()
    plans = row[0]
    return plans[0]


def find_postgres_bin_directory():
    if os.getenv("PG_BIN"):
        return Path(os.environ["PG_BIN"])

    initdb_path = shutil.which("initdb")
    if initdb_path:
        return Path(initdb_path).parent

    programs = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
    for version in range(20, 13, -1):
        folder = programs / "PostgreSQL" / str(version) / "bin"
        if (folder / "initdb.exe").exists():
            return folder

    raise FileNotFoundError("Set PG_BIN to your PostgreSQL bin directory.")


def run_postgres_tool(folder, name, *arguments):
    extension = ".exe" if os.name == "nt" else ""
    executable = folder / (name + extension)
    subprocess.run(
        [executable, *arguments],
        check=True,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL if name == "pg_ctl" else subprocess.PIPE,
        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
    )


def initialize_database(folder, data, password, port):
    password_file = data.parent / "init.pw"
    password_file.write_text(password + "\n", encoding="ascii")
    try:
        run_postgres_tool(
            folder,
            "initdb",
            "-D",
            data,
            "-U",
            "lab_admin",
            "--encoding=UTF8",
            "--locale=C",
            "--auth=scram-sha-256",
            f"--pwfile={password_file}",
        )
    finally:
        password_file.unlink(missing_ok=True)

    config = data / "postgresql.conf"
    with config.open("a", encoding="ascii") as output:
        output.write("\nlisten_addresses = '127.0.0.1'\n")
        output.write(f"port = {port}\n")
        output.write("unix_socket_directories = ''\n")
        output.write("password_encryption = 'scram-sha-256'\n")


@contextmanager
def open_temporary_database():
    folder = find_postgres_bin_directory()
    password = secrets.token_urlsafe(32)
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        port = listener.getsockname()[1]

    parent = Path(tempfile.gettempdir()).resolve()
    root = Path(tempfile.mkdtemp(prefix="sqlproject-", dir=parent))
    data = root / "data"
    log = root / "postgres.log"

    try:
        initialize_database(folder, data, password, port)
        run_postgres_tool(
            folder, "pg_ctl", "start", "-w", "-D", data, "-l", log
        )
        with psycopg.connect(
            host="127.0.0.1",
            port=port,
            dbname="postgres",
            user="lab_admin",
            password=password,
            connect_timeout=8,
            autocommit=True,
            prepare_threshold=None,
        ) as connection:
            yield connection
    except subprocess.CalledProcessError as error:
        details = (error.stderr or b"").decode(errors="replace")
        if log.exists():
            details += log.read_text(errors="replace")
        raise RuntimeError(f"{error}\n{details[-2000:]}") from error
    finally:
        if (data / "postmaster.pid").exists():
            run_postgres_tool(
                folder, "pg_ctl", "stop", "-m", "fast", "-w", "-D", data
            )
        if (
            root.resolve() == root
            and root.parent == parent
            and root.name.startswith("sqlproject-")
            and not (data / "postmaster.pid").exists()
        ):
            shutil.rmtree(root)


def create_read_only_viewer(connection):
    password = secrets.token_urlsafe(16)
    create_role = sql.SQL("CREATE ROLE viewer LOGIN PASSWORD {}")
    connection.execute(create_role.format(sql.Literal(password)))
    connection.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
    connection.execute("GRANT USAGE ON SCHEMA public TO viewer")
    connection.execute("GRANT SELECT ON ALL TABLES IN SCHEMA public TO viewer")
    return password


def fetch_order_page(connection, order_ids):
    query = """
        SELECT order_id, p.code,
               encode(d.cyphered_code, 'hex') AS det,
               encode(r.cyphered_code, 'hex') AS rand,
               encode(r.rand_key, 'hex') AS nonce,
               encode(t.cyphered_code, 'hex') AS tagged,
               encode(t.rand_key, 'hex') AS tagged_nonce,
               encode(t.tag, 'hex') AS tag
        FROM orders_plain p
        JOIN orders_det d USING (order_id)
        JOIN orders_rand r USING (order_id)
        JOIN orders_tag t USING (order_id)
        WHERE order_id = ANY(%s)
        ORDER BY order_id
    """
    with connection.cursor(row_factory=dict_row) as cursor:
        cursor.execute(query, (order_ids,))
        return cursor.fetchall()
