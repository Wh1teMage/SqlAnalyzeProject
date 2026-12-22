import csv
import json
from pathlib import Path


def write_csv_file(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)


def write_json_file(path, data):
    text = json.dumps(data, indent=2, ensure_ascii=False)
    path.write_text(text, encoding="utf-8")


def write_html_report(path, results):
    template = (
        Path(__file__).with_name("report.html").read_text(encoding="utf-8")
    )
    data = json.dumps(results, ensure_ascii=False).replace("<", "\\u003c")
    html = template.replace("__RESULTS_JSON__", data)
    path.write_text(html, encoding="utf-8")


def save_benchmark_results(results, destination):
    destination = destination.resolve()
    destination.mkdir(parents=True, exist_ok=True)
    storage = []
    frequencies = []
    searches = []
    samples = []
    plans = []

    for batch in results["batches"]:
        size = batch["size"]
        for table in batch["storage"]:
            storage.append({"size": size, **table})
        for field in batch["frequencies"]:
            frequencies.append({"size": size, **field})

        for search in batch["searches"]:
            summary = search.copy()
            times = summary.pop("samples_ms")
            plan = summary.pop("plan")
            searches.append({"size": size, **summary})

            scenario = {
                "size": size,
                "case": search["case"],
                "method": search["method"],
            }
            query = results["queries"][search["method"]]
            plans.append({**scenario, "sql": query, "explain": plan})
            for number, elapsed_ms in enumerate(times, start=1):
                samples.append(
                    {
                        **scenario,
                        "round": number,
                        "client_ms": elapsed_ms,
                    }
                )

    write_csv_file(destination / "storage.csv", storage)
    write_csv_file(destination / "frequencies.csv", frequencies)
    write_csv_file(destination / "search.csv", searches)
    write_csv_file(destination / "samples.csv", samples)
    write_json_file(destination / "plans.json", plans)
    write_json_file(destination / "results.json", results)
    report = destination / "report.html"
    write_html_report(report, results)
    return report
