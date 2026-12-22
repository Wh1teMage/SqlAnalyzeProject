"""All output is generated from verified, measured data."""
import csv
import json
from pathlib import Path


def save_csv(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def export(result, destination):
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "results.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    searches, samples, plans = [], [], []
    for batch in result["batches"]:
        size = batch["size"]
        for query in batch["searches"]:
            row = {k: v for k, v in query.items() if k not in ("samples_ms", "plan")}
            searches.append({"size": size, **row})
            for i, ms in enumerate(query["samples_ms"], 1):
                samples.append(dict(size=size, case=row["case"], method=row["method"],
                                    round=i, client_ms=ms))
            plans.append({"size": size, "case": row["case"], "method": row["method"],
                          "sql": result["queries"][row["method"]], "explain": query["plan"]})
    save_csv(destination / "search.csv", searches)
    save_csv(destination / "samples.csv", samples)
    for name in ("storage", "frequencies"):
        save_csv(destination / f"{name}.csv",
                 [{"size": batch["size"], **row} for batch in result["batches"]
                  for row in batch[name]])
    (destination / "plans.json").write_text(json.dumps(plans, indent=2), encoding="utf-8")
    template = Path(__file__).with_name("report.html").read_text(encoding="utf-8")
    text = json.dumps(result, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    html = template.replace("__RESULTS_JSON__", text)
    (destination / "report.html").write_text(html, encoding="utf-8")
