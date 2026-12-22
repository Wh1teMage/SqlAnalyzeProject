import argparse
import sys
import webbrowser
from pathlib import Path

import psycopg

from lab import database
from lab.bench import (
    benchmark_dataset,
    collect_benchmark_settings,
    measure_search,
)
from lab.crypto import OrderEncryption
from lab.export import save_benchmark_results


def read_command_line_options():
    parser = argparse.ArgumentParser(
        description="Benchmark PostgreSQL order searches"
    )
    parser.add_argument("--sizes", nargs="+", type=int, help="Rows per table")
    parser.add_argument("--repeats", type=int, help="Measured rounds per size")
    parser.add_argument(
        "--seed", type=int, default=42, help="Order generation seed"
    )
    parser.add_argument(
        "--quick", action="store_true", help="1000 rows and 3 rounds"
    )
    parser.add_argument("--out", type=Path, help="Report directory")
    parser.add_argument(
        "--explore", action="store_true", help="Enable live searches"
    )
    parser.add_argument(
        "--open", action="store_true", help="Open the HTML report"
    )
    options = parser.parse_args()

    if options.quick:
        if options.sizes or options.repeats is not None:
            parser.error(
                "--quick cannot be combined with --sizes or --repeats"
            )
        options.sizes = [1000]
        options.repeats = 3

    if options.sizes is None:
        options.sizes = [10_000, 100_000]
    if options.repeats is None:
        options.repeats = 30
    if options.out is None:
        folder = "quick-results" if options.quick else "results"
        options.out = Path(__file__).parent / folder

    if min(options.sizes) < 20 or options.repeats < 1:
        parser.error("Use at least 20 orders and one repetition.")
    if len(set(options.sizes)) != len(options.sizes):
        parser.error("Use distinct dataset sizes.")
    return options


def run_interactive_search(connection, encryption):
    password = database.create_read_only_viewer(connection)
    print(f"pgAdmin | 127.0.0.1:{connection.info.port} | database postgres")
    print(f"User viewer | temporary password: {password}")
    print(
        "Enter a code or use docs/pgadmin.md in pgAdmin. Press Enter to exit."
    )

    while True:
        try:
            code = input("Customer (C042, C017, C099 or B000-B999) > ")
        except EOFError:
            return

        code = code.strip().upper()
        if not code:
            return
        if len(code) != 4 or not code.isascii() or not code.isalnum():
            print("Enter four ASCII letters or digits.")
            continue

        expected_ids = None
        for method in database.SEARCH_QUERIES:
            result = measure_search(connection, encryption, method, code)
            order_ids = sorted(result["order_ids"])
            if expected_ids is None:
                expected_ids = order_ids
            if order_ids != expected_ids:
                raise RuntimeError("Search results disagree")
            print(
                f"{method:6} | {result['elapsed_ms']:9.3f} ms"
                f" | fetched {result['fetched']:8}"
                f" | matches {len(order_ids):7}"
                f" | first IDs {order_ids[:6]}"
            )


def main():
    options = read_command_line_options()
    print("Starting isolated PostgreSQL ...", flush=True)
    with database.open_temporary_database() as connection:
        database.create_order_tables(connection)
        settings = collect_benchmark_settings(
            connection, options.repeats, options.seed
        )
        batches = []
        for size in sorted(options.sizes):
            encryption = OrderEncryption()
            batch = benchmark_dataset(
                connection, encryption, size, options.repeats, options.seed
            )
            batches.append(batch)

        results = {
            "meta": settings,
            "queries": database.SEARCH_QUERIES,
            "batches": batches,
        }
        report = save_benchmark_results(results, options.out)
        searches = sum(len(batch["searches"]) for batch in batches)
        print(f"Verified {searches * options.repeats} timed lookups.")
        print(f"Report: {report}")
        if options.open:
            webbrowser.open(report.as_uri())
        if options.explore:
            run_interactive_search(connection, encryption)

    print("Temporary PostgreSQL stopped and its data removed.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("Interrupted.")
    except (OSError, RuntimeError, psycopg.Error) as error:
        sys.exit(f"Lab failed: {error}")
