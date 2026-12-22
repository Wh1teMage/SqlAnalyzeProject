"""Benchmark PostgreSQL plans separately from complete client lookups."""
import math
import platform
import random
import statistics
from datetime import datetime
from pathlib import Path
from time import perf_counter_ns

import cryptography
import psycopg
from psycopg import sql
from psycopg.rows import dict_row

from .crypto import Client
from .data import CASES, orders

ROOT = Path(__file__).resolve().parents[1]
QUERIES = {
    "plain": "SELECT order_id, code FROM orders_plain WHERE code = %s",
    "det": "SELECT order_id, ct FROM orders_det WHERE ct = %s",
    "rand": "SELECT order_id, ct, nonce FROM orders_rand",
    "tag": "SELECT order_id, ct, nonce FROM orders_tag WHERE tag = %s",
}
TYPES = {
    "plain": ["int8", "text"], "det": ["int8", "bytea"],
    "rand": ["int8", "bytea", "bytea"], "tag": ["int8", "bytea", "bytea", "bytea"],
}


def statement(filename):
    return (ROOT / "sql" / filename).read_text(encoding="utf-8")


def rows_as_dicts(db, name):
    with db.cursor(row_factory=dict_row) as cur:
        return cur.execute(statement(name)).fetchall()


def load_table(db, client, method, data):
    command = sql.SQL("COPY {} FROM STDIN (FORMAT BINARY)").format(
        sql.Identifier(f"orders_{method}"))
    start = perf_counter_ns()
    # autocommit=True. The timer includes COPY completion and commit.
    with db.cursor() as cur, cur.copy(command) as stream:
        stream.set_types(TYPES[method])
        for order_id, code in data:
            stream.write_row(client.encode(method, order_id, code))
    return (perf_counter_ns() - start) / 1e6


def search(db, client, method, code):
    start = perf_counter_ns()
    params = client.parameter(method, code)
    with db.cursor(binary=True) as cur:
        cur.execute(QUERIES[method], params)
        ids = client.matching_ids(method, code, cur)
        fetched = cur.rowcount
    elapsed = (perf_counter_ns() - start) / 1e6
    return ids, elapsed, fetched


def get_plan(db, client, method, code):
    query = "EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + QUERIES[method]
    return db.execute(query, client.parameter(method, code)).fetchone()[0][0]


def example(db):
    # The experimenter can compare the four copies, unlike the observer
    # in the snapshot threat model. SQL compares full bytes, never prefixes.
    preview = statement("05_demo.sql").split(";", 1)[0]
    with db.cursor(row_factory=dict_row) as cur:
        return cur.execute(preview).fetchall()


def measure_size(db, size, repeats, seed, progress=print):
    data = orders(size, seed)
    client = Client()
    expected = {case: [i for i, value in data if value == code]
                for case, code in CASES.items()}
    progress(f"{size:,} orders | loading 4 tables ...")
    db.execute("TRUNCATE orders_plain, orders_det, orders_rand, orders_tag")
    loads = {m: load_table(db, client, m, data) for m in QUERIES}
    db.execute(statement("02_analyze.sql"))
    sizes = rows_as_dicts(db, "03_storage.sql")
    frequencies = rows_as_dicts(db, "04_frequency.sql")
    if any(row["total_rows"] != size for row in frequencies):
        raise AssertionError("Incomplete load")
    for item in sizes:
        item["load_ms"] = loads[item["method"]]
    tasks = [(case, method) for case in CASES for method in QUERIES]
    timings = {t: [] for t in tasks}
    rows_fetched = {}
    rng = random.Random(seed + size)
    # First pass warms each query. Alternate methods and cases in a seeded
    # random order. All lookups are checked, outside the timed interval.
    for turn in range(repeats + 1):
        rng.shuffle(tasks)
        for case, method in tasks:
            ids, ms, fetched = search(db, client, method, CASES[case])
            if sorted(ids) != expected[case]:
                raise AssertionError(f"Incorrect order IDs for {case} / {method}")
            rows_fetched[case, method] = fetched
            if turn:
                timings[case, method].append(ms)
        if turn == 0 or turn % 5 == 0 or turn == repeats:
            progress(f"  {turn}/{repeats} rounds | all order IDs verified")
    results = []
    for (case, method), times in timings.items():
        plan = get_plan(db, client, method, CASES[case])
        node = plan["Plan"]
        results.append({
            "case": case, "code": CASES[case], "method": method,
            "matches": len(expected[case]), "fetched": rows_fetched[case, method],
            "median_ms": statistics.median(times),
            "p95_ms": sorted(times)[math.ceil(.95 * repeats) - 1],
            "plan_type": node["Node Type"], "server_ms": plan["Execution Time"],
            "hit_blocks": node["Shared Hit Blocks"], "read_blocks": node["Shared Read Blocks"],
            "samples_ms": times, "plan": plan,
        })
    return {"size": size, "storage": sizes, "frequencies": frequencies, "preview": example(db),
            "searches": results}, client


def benchmark(db, sizes, repeats, seed, progress=print):
    db.execute(statement("01_schema.sql"))
    pg = db.execute("SELECT current_setting('server_version'), current_setting('shared_buffers'), "
                    "current_setting('work_mem'), current_setting('block_size')").fetchone()
    info = dict(postgres=pg[0], shared_buffers=pg[1], work_mem=pg[2], block_size=int(pg[3]),
                system=f"{platform.system()} {platform.release()} {platform.machine()}",
                python=platform.python_version(), psycopg=psycopg.__version__,
                cryptography=cryptography.__version__, seed=seed, repeats=repeats,
                started=datetime.now().astimezone().isoformat(timespec="seconds"))
    results = []
    for size in sizes:
        batch, client = measure_size(db, size, repeats, seed, progress)
        results.append(batch)
    return {"meta": info, "queries": QUERIES, "batches": results}, client
