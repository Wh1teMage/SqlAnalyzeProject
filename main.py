"""Command line entry point for the PostgreSQL searchable encryption lab."""
import argparse
import sys
import webbrowser
from pathlib import Path

import psycopg

from lab.bench import QUERIES, ROOT, benchmark, search
from lab.cluster import create_viewer, temporary_cluster
from lab.export import export


def explore(db, client):
    password = create_viewer(db)
    print(f"\npgAdmin | 127.0.0.1 | port {db.info.port} | database postgres | user viewer")
    print(f"Temporary viewer password: {password}")
    print("Run sql/05_demo.sql in pgAdmin, or type a code here. Enter exits and stops the server.")
    while True:
        try:
            code = input("Customer (C042, C017, C099 or B000-B999) > ").strip().upper()
        except EOFError:
            return
        if not code:
            return
        if len(code) != 4 or not code.isascii() or not code.isalnum():
            print("Enter four ASCII letters or digits.")
            continue
        reference = None
        for method in QUERIES:
            ids, ms, fetched = search(db, client, method, code)
            ids.sort()
            if reference is not None and ids != reference:
                raise AssertionError("Search results disagree")
            reference = ids
            print(f"{method:6} | {ms:9.3f} ms | fetched {fetched:8} | matches {len(ids):7}"
                  f" | first IDs {ids[:6]}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", nargs="+", type=int, help="Rows per table, default 10000 100000")
    parser.add_argument("--repeats", type=int, help="Timed searches per method/case, default 30")
    parser.add_argument("--seed", type=int, default=42, help="Synthetic dataset and query order only")
    parser.add_argument("--quick", action="store_true", help="1000 rows and 3 measured repetitions")
    parser.add_argument("--out", type=Path, help="Output directory (default results, or quick-results)")
    parser.add_argument("--explore", action="store_true", help="Keep the last dataset open until Enter")
    parser.add_argument("--open", action="store_true", help="Open the report in the default browser")
    args = parser.parse_args()
    if args.quick and (args.sizes is not None or args.repeats is not None):
        parser.error("--quick cannot be combined with --sizes or --repeats")
    sizes = [1000] if args.quick else args.sizes or [10_000, 100_000]
    repeats = 3 if args.quick else args.repeats if args.repeats is not None else 30
    if min(sizes) < 20 or len(set(sizes)) != len(sizes) or repeats < 1:
        parser.error("Use distinct sizes >= 20 and at least one repetition.")
    destination = (args.out or ROOT / ("quick-results" if args.quick else "results")).resolve()
    print("Starting isolated PostgreSQL on loopback ...", flush=True)
    with temporary_cluster() as db:
        result, client = benchmark(db, sorted(sizes), repeats, args.seed,
                                   progress=lambda msg: print(msg, flush=True))
        export(result, destination)
        report = destination / "report.html"
        lookups = sum(len(batch["searches"]) for batch in result["batches"]) * repeats
        print(f"Verified {lookups} timed lookups. Report: {report}", flush=True)
        if args.open:
            webbrowser.open(report.as_uri())
        if args.explore:
            explore(db, client)
    print("Temporary PostgreSQL stopped and its data removed.")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        sys.exit("Interrupted.")
    except (OSError, RuntimeError, psycopg.Error) as error:
        sys.exit(f"Lab failed: {error}")
