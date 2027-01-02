"""Compare Adaptive models only on matching release snapshots and case sets."""
import json
from pathlib import Path

from study_report import metrics


def compare(left, right):
    for key in ("version", "schema", "bank", "corpus", "embedding", "judge", "split"):
        if left[key] != right[key]:
            raise ValueError(f"Cannot compare different {key} values")
    if left["model"] == right["model"]:
        raise ValueError("Expected distinct answer models")
    def ids(run):
        return sorted((r["id"], r["split"], r["kind"], r["status"] == "skipped") for r in run["cases"])
    if ids(left) != ids(right):
        raise ValueError("Different question sets or source eligibility")
    lines = [f"# Adaptive comparison · v{left['version']}", "",
             f"{left['documents']} Markdown documents · {left['embedding']} · {left['judge']} reviewer", "",
             "| Sample | Model | Passed | Complete | Claim support | Valid citations | Ungraded / errors | Median / p95 ms |",
             "| --- | --- | --- | --- | --- | --- | --- | --- |"]
    for label, include in [
            ("All eligible", lambda r: True),
            ("Development", lambda r: r["split"] == "development"),
            ("Holdout", lambda r: r["split"] == "holdout"),
            ("Multi-document", lambda r: r["kind"] == "multi-document"),
            ("Both facts searched", lambda r: r.get("events", []).count("fact_search") == 2),
            ("Plan accepted", lambda r: "plan_verified" in r.get("events", []))]:
        for run in (left, right):
            m = metrics([r for r in run["cases"] if include(r)])
            times = f"{m['median']:.0f} / {m['p95']}" if m["n"] else "—"
            lines.append(f"| {label} | {run['model']} | {m['passed']}/{m['n']} | {m['complete']}/{m['n']} | "
                         f"{m['supported']}/{m['claims']} | {m['valid']}/{m['citations']} | "
                         f"{m['stages'].get('ungraded',0)} / {m['stages'].get('error',0)} | {times} |")
    lines += ["", "## Paired outcomes", ""]
    a, b = [{r["id"]: r for r in run["cases"]} for run in (left, right)]
    graded = [k for k in a if a[k].get("passed") is not None and b[k].get("passed") is not None]
    for x, y, label in ((True, True, "Both passed"), (False, False, "Both missed"),
                        (True, False, left["model"]+" only"), (False, True, right["model"]+" only")):
        lines.append(f"- {label} · {sum(a[k]['passed'] is x and b[k]['passed'] is y for k in graded)}")
    lines += ["", "Paired outcomes exclude skips, errors and ungraded responses. Aggregate scores retain "
              "errors and ungraded responses in their denominators. Planning subsets can differ by model. "
              "Acceptance means the answer model approved the plan. The separate reviewer determines study passes."]
    return "\n".join(lines)+"\n"


if __name__ == "__main__":
    directory = Path("reports")
    runs = [json.loads((directory/f"study-{name}-all.json").read_text())
            for name in ("qwen2.5-1.5b", "qwen3-4b")]
    report = compare(*runs)
    (directory/"study-comparison.md").write_text(report)
    print(report)
