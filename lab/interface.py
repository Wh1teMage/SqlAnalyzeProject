import io
import json
import os
import re
import signal
import webbrowser
import zipfile
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Lock
from time import monotonic

from . import bench, database
from .crypto import OrderEncryption
from .data import generate_orders
from .export import save_benchmark_results

WEB = Path(__file__).with_name("web")
REPORTS = WEB.parents[1] / "gui-results"
FILES = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/style.css": ("style.css", "text/css"),
    "/favicon.ico": ("vault.svg", "image/svg+xml"),
    "/vault.svg": ("vault.svg", "image/svg+xml"),
}


class SearchLab:
    def __init__(self, connection):
        self.connection = connection
        self.version = database.read_postgres_settings(connection)["postgres"]
        self.size = 0
        self.report = None

    def load_orders(self, size):
        if self.size == size:
            return
        self.size = 0
        self.encryption = OrderEncryption()
        self.orders = generate_orders(size, 42)
        bench.measure_load_times(self.connection, self.encryption, self.orders)
        self.size = size

    def matching_ids(self, code):
        return [number for number, value in self.orders if value == code]

    def compare_searches(self, code, repeats):
        expected_ids = self.matching_ids(code)
        results = []
        for method, sql in database.SEARCH_QUERIES.items():
            result = bench.benchmark_search(
                self.connection,
                self.encryption,
                method,
                code,
                repeats,
                expected_ids,
            )
            result["sql"] = sql
            results.append(result)
        return {"results": results, "version": self.version}

    def run_experiment(self, size, repeats):
        settings = bench.collect_benchmark_settings(
            self.connection, repeats, 42
        )
        batches = []
        self.size = 0
        for rows in [10000, 100000] if size == 0 else [size]:
            encryption = OrderEncryption()
            batches.append(
                bench.benchmark_dataset(
                    self.connection, encryption, rows, repeats, 42
                )
            )
        results = {
            "meta": settings,
            "queries": database.SEARCH_QUERIES,
            "batches": batches,
        }
        folder = REPORTS / datetime.now().strftime("%Y-%m-%d_%H-%M-%S-%f")
        self.report = save_benchmark_results(results, folder)
        return {"total": len(batches) * 12 * repeats, "folder": str(folder)}

    def process(self, path, options):
        size = int(options["size"])
        repeats = int(options["repeats"])
        if repeats not in (1, 3, 10, 30):
            raise ValueError("Неверное число повторов")
        if size not in (1000, 10000, 100000) and not (
            size == 0 and path == "/experiment"
        ):
            raise ValueError("Неверный размер таблицы")
        if path == "/experiment":
            return self.run_experiment(size, repeats)

        code = options["code"].upper()
        if not re.fullmatch("[A-Z0-9]{4}", code):
            raise ValueError("Введите четыре латинские буквы или цифры")
        self.load_orders(size)
        if path == "/search":
            return self.compare_searches(code, repeats)
        if path == "/data":
            ids = (
                self.matching_ids(code)
                if options["filtered"]
                else range(101, 101 + size)
            )
            start = max(0, int(options["page"])) * 10
            return {
                "total": len(ids),
                "rows": database.fetch_order_page(
                    self.connection, list(ids[start : start + 10])
                ),
                "storage": database.fetch_table_sizes(self.connection),
                "frequencies": database.fetch_value_frequencies(
                    self.connection
                ),
            }
        raise ValueError("Неизвестная команда")


class InterfaceHandler(BaseHTTPRequestHandler):
    timeout = 8

    def log_message(self, format, *args):
        pass

    def send_content(self, data, mime, status=200):
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(data)

    def send_json(self, value, status=200):
        self.send_content(
            json.dumps(value).encode(), "application/json", status
        )

    def local_request(self):
        port = self.server.server_port
        return self.headers.get("Host") in {
            f"127.0.0.1:{port}",
            f"localhost:{port}",
        }

    def do_GET(self):
        if not self.local_request():
            return self.send_error(403)
        if self.path in FILES:
            name, mime = FILES[self.path]
            return self.send_content((WEB / name).read_bytes(), mime)
        if self.path == "/results.zip" and self.server.lab.report:
            folder = self.server.lab.report.parent
            archive = io.BytesIO()
            with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as output:
                for file in folder.iterdir():
                    if file.is_file() and not file.is_symlink():
                        output.write(file, file.name)
            return self.send_content(archive.getvalue(), "application/zip")
        if self.path == "/report" and self.server.lab.report:
            return self.send_content(
                self.server.lab.report.read_bytes(), "text/html"
            )
        self.send_error(404)

    def do_POST(self):
        if not self.local_request() or self.headers.get("X-Lab") != "1":
            return self.send_error(403)
        length = int(self.headers.get("Content-Length", 0))
        if not 0 <= length <= 2048:
            return self.send_error(400)
        payload = self.rfile.read(length)
        self.server.last_seen = monotonic()
        if self.path == "/ping":
            return self.send_json({})
        if self.path == "/stop":
            self.send_json({})
            self.server.running = False
            return
        try:
            with self.server.lock:
                result = self.server.lab.process(
                    self.path, json.loads(payload)
                )
                self.server.last_seen = monotonic()
        except Exception as error:
            return self.send_json({"error": str(error)}, 400)
        self.send_json(result)


def main():
    with database.open_temporary_database() as connection:
        database.create_order_tables(connection)
        port = int(os.getenv("LAB_PORT", "0"))
        host = "0.0.0.0" if port else "127.0.0.1"
        with ThreadingHTTPServer((host, port), InterfaceHandler) as server:
            server.daemon_threads = False
            server.lab = SearchLab(connection)
            server.lock = Lock()
            server.timeout = 1
            server.last_seen = monotonic()
            server.running = True
            url = f"http://127.0.0.1:{server.server_port}/"

            def stop_server(signum, frame):
                server.running = False

            if port:
                signal.signal(signal.SIGTERM, stop_server)
                print(f"Open {url}")
            elif not webbrowser.open(url):
                raise RuntimeError("Не удалось открыть браузер")
            while server.running:
                if not port and monotonic() - server.last_seen > 180:
                    break
                server.handle_request()


if __name__ == "__main__":
    main()
