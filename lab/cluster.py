"""A fresh loopback-only PostgreSQL instance. Never start, stop or modify a service."""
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


def binary_dir():
    if os.getenv("PG_BIN"):
        return Path(os.environ["PG_BIN"])
    if path := shutil.which("initdb"):
        return Path(path).parent
    if os.name == "nt":
        base = Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "PostgreSQL"
        for version in range(20, 13, -1):
            folder = base / str(version) / "bin"
            if (folder / "initdb.exe").exists():
                return folder
    raise FileNotFoundError("Set PG_BIN to the PostgreSQL bin directory with initdb and pg_ctl.")


def run_tool(folder, name, *args):
    exe = folder / (name + (".exe" if os.name == "nt" else ""))
    cmd = [str(exe), *map(str, args)]
    # On Windows postgres may inherit pg_ctl's output handles. A pipe then
    # stays open until shutdown, blocking communicate() after pg_ctl exits.
    start = name == "pg_ctl" and args[0] == "start"
    result = subprocess.run(cmd, stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL if start else subprocess.PIPE,
                            stderr=subprocess.STDOUT,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if result.returncode:
        msg = (result.stdout or b"").decode("utf-8", "replace")
        raise RuntimeError(f"{name} exited with {result.returncode}.\n{msg}")


@contextmanager
def temporary_cluster():
    """Confine all files to a directory created by this invocation."""
    folder = binary_dir()
    parent = Path(tempfile.gettempdir()).resolve()
    root = Path(tempfile.mkdtemp(prefix="sqlproject-", dir=parent))
    data = root / "data"
    log = root / "postgres.log"
    password = secrets.token_urlsafe(32)
    pw_file = root / "init.pw"
    try:
        pw_file.write_text(password + "\n", encoding="ascii")
        try:
            run_tool(folder, "initdb", "-D", data, "-U", "lab_admin", "--encoding=UTF8",
                     "--locale=C", "--auth=scram-sha-256", f"--pwfile={pw_file}")
        finally:
            pw_file.unlink(missing_ok=True)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        with (data / "postgresql.conf").open("a", encoding="ascii") as conf:
            conf.write(f"\nlisten_addresses = '127.0.0.1'\nport = {port}\n")
            conf.write("unix_socket_directories = ''\npassword_encryption = 'scram-sha-256'\n")
        try:
            run_tool(folder, "pg_ctl", "start", "-w", "-D", data, "-l", log)
        except RuntimeError as err:
            detail = log.read_text(encoding="utf-8", errors="replace") if log.exists() else ""
            raise RuntimeError(f"{err}\n{detail[-2000:]}") from err
        with psycopg.connect(host="127.0.0.1", port=port, dbname="postgres",
                             user="lab_admin", password=password, connect_timeout=8,
                             autocommit=True, prepare_threshold=None) as conn:
            yield conn
    finally:
        if (data / "postmaster.pid").exists():
            run_tool(folder, "pg_ctl", "stop", "-m", "fast", "-w", "-D", data)
        if (root.resolve() == root and root.parent == parent and root.name.startswith("sqlproject-")
                and not (data / "postmaster.pid").exists()):
            shutil.rmtree(root)


def create_viewer(conn):
    """Provide optional read-only pgAdmin access until this process exits."""
    pwd = secrets.token_urlsafe(16)
    conn.execute(sql.SQL("CREATE ROLE viewer LOGIN PASSWORD {}").format(sql.Literal(pwd)))
    conn.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
    conn.execute("GRANT USAGE ON SCHEMA public TO viewer")
    conn.execute("GRANT SELECT ON ALL TABLES IN SCHEMA public TO viewer")
    return pwd
