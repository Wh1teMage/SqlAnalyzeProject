import math
import platform
import statistics
from datetime import datetime
from timeit import default_timer as timer

import cryptography
import psycopg

from . import database
from .data import SEARCH_CASES, generate_orders


def collect_benchmark_settings(connection, repeats, seed):
    settings = database.read_postgres_settings(connection)
    settings["system"] = " ".join(
        [platform.system(), platform.release(), platform.machine()]
    )
    settings["python"] = platform.python_version()
    settings["psycopg"] = psycopg.__version__
    settings["cryptography"] = cryptography.__version__
    settings["seed"] = seed
    settings["repeats"] = repeats
    settings["started"] = (
        datetime.now().astimezone().isoformat(timespec="seconds")
    )
    return settings


def measure_load_times(connection, encryption, orders):
    database.clear_order_tables(connection)
    load_times = {}
    for method in database.SEARCH_QUERIES:
        start = timer()
        database.insert_orders(connection, encryption, method, orders)
        load_times[method] = (timer() - start) * 1000

    database.update_table_statistics(connection)
    return load_times


def measure_search(connection, encryption, method, code):
    start = timer()
    result = database.search_orders_by_code(
        connection, encryption, method, code
    )
    result["elapsed_ms"] = (timer() - start) * 1000
    return result


def benchmark_search(
    connection, encryption, method, code, repeats, expected_ids
):
    database.search_orders_by_code(connection, encryption, method, code)

    times = []
    for _ in range(repeats):
        result = measure_search(connection, encryption, method, code)
        if sorted(result["order_ids"]) != expected_ids:
            raise RuntimeError(f"Incorrect order IDs for {code} / {method}")
        times.append(result["elapsed_ms"])

    plan = database.explain_search_query(connection, encryption, method, code)
    scan = plan["Plan"]
    percentile_index = math.ceil(0.95 * repeats) - 1
    return {
        "code": code,
        "method": method,
        "matches": len(expected_ids),
        "fetched": result["fetched"],
        "samples_ms": times,
        "median_ms": statistics.median(times),
        "p95_ms": sorted(times)[percentile_index],
        "plan_type": scan["Node Type"],
        "server_ms": plan["Execution Time"],
        "hit_blocks": scan["Shared Hit Blocks"],
        "read_blocks": scan["Shared Read Blocks"],
        "plan": plan,
    }


def benchmark_dataset(connection, encryption, size, repeats, seed):
    print(f"Loading {size:,} orders per table ...", flush=True)
    orders = generate_orders(size, seed)
    load_times = measure_load_times(connection, encryption, orders)

    storage = database.fetch_table_sizes(connection)
    for table in storage:
        table["load_ms"] = load_times[table["method"]]

    frequencies = database.fetch_value_frequencies(connection)
    searches = []
    for case, code in SEARCH_CASES.items():
        print(f"Searching for {code} ({case}) ...", flush=True)
        expected_ids = [
            order_id for order_id, customer in orders if customer == code
        ]
        for method in database.SEARCH_QUERIES:
            search = benchmark_search(
                connection, encryption, method, code, repeats, expected_ids
            )
            searches.append({"case": case, **search})

    return {
        "size": size,
        "storage": storage,
        "frequencies": frequencies,
        "preview": database.fetch_order_preview(connection),
        "searches": searches,
    }
