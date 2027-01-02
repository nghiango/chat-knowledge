"""Publish matched Adaptive 4B runs without mixing them with planner studies."""
import json
from pathlib import Path
from statistics import mean

import study_report


def compare(base, cross):
    if (base["variant"], cross["variant"]) != ("baseline", "cross") or base["planning"] or cross["planning"]:
        raise ValueError("Expected unplanned baseline and cross-encoder runs")
    for key in ("model", "judge", "embedding", "schema", "bank", "corpus", "split"):
        if base[key] != cross[key]:
            raise ValueError(f"Cannot compare different {key} values")
    def signature(run):
        return sorted((r["id"], r["split"], r["kind"], r["status"] == "skipped") for r in run["cases"])
    if signature(base) != signature(cross):
        raise ValueError("Different eligible questions")
    lines = ["# Adaptive ranking comparison", "",
             f"{base['documents']} Markdown documents · {base['model']} · {base['judge']} reviewer · planning off", "",
             "| Group | Ranking | Passed | Complete | First hit | First five | Supported claims | Valid citations | Median / p95 ms |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for group, include in [("All", lambda r: True), ("Development", lambda r: r["split"] == "development"),
                           ("Holdout", lambda r: r["split"] == "holdout"),
                           ("Multi-document", lambda r: r["kind"] == "multi-document")]:
        for run in (base, cross):
            rows = [r for r in run["cases"] if include(r)]
            m = study_report.metrics(rows)
            times = f"{m['median']:.0f} / {m['p95']}" if m["n"] else "—"
            def coverage(field):
                values = [r[field] for r in rows if field in r]
                return f"{mean(values):.1%}" if values else "—"
            lines.append(f"| {group} | {run['variant']} | {m['passed']}/{m['n']} | {m['complete']}/{m['n']} | "
                         f"{coverage('topRecall')} | {coverage('firstRecall')} | {m['supported']}/{m['claims']} | "
                         f"{m['valid']}/{m['citations']} | {times} |")
    a,b = [{r["id"]:r for r in run["cases"]} for run in (base,cross)]
    paired = [k for k in a if a[k].get("passed") is not None and b[k].get("passed") is not None]
    lines += ["", f"## Paired grades ({len(paired)})", ""]
    for label, value in [("Gained", True), ("Lost", False)]:
        ids = [k for k in paired if b[k]["passed"] == value and a[k]["passed"] != value]
        lines.append(f"- {label} ({len(ids)}) — " + (", ".join(ids) or "none"))
    windows = [r["replay"] for r in cross["cases"] if r.get("replay")]
    if not windows:
        raise ValueError("No scored windows")
    lines += ["", f"## Same candidates ({len(windows)} questions)", "",
              "| Order | First hit | First five | Near duplicates in first five |", "| --- | --- | --- | --- |"]
    for key in ("original", "encoder", "diverse"):
        group = [window[key] for window in windows]
        lines.append(f"| {key} | {mean(r['top'] for r in group):.1%} | {mean(r['five'] for r in group):.1%} | "
                     f"{sum(r['duplicates'] for r in group)} |")
    lines += ["", "First hit and first five measure average coverage of two literal markers in the candidate stream. "
              "They are proxies for relevance and can miss paraphrases or count incidental mentions.",
              "", "The full comparison includes a wider candidate window and duplicate handling. The same-candidate "
              "table follows the first scored search per question before scoring, after MiniLM and after deferring "
              "near duplicates. Exact definitions retain first place. The replay does not regenerate answers.",
              "", "Paired grades exclude unavailable reviews. Aggregate pass counts include errors and ungraded cases "
              "and omit skipped questions. Answer timing excludes independent review."]
    return "\n".join(lines)+"\n"


def publish(directory):
    targets = [directory/f"study-{variant}.json" for variant in ("baseline", "cross")]
    raw = [path.with_suffix(".json.tmp") for path in targets]
    runs = [json.loads(p.read_text()) for p in raw]
    report = compare(*runs)
    if any(not any(row.get("passed") is not None for row in run["cases"]) for run in runs):
        raise ValueError("Missing grades")
    for source, target in zip(raw, targets):
        study_report.publish(source, target)
    (directory/"study-ranking.md").write_text(report)
    print(report)


if __name__ == "__main__":
    publish(Path("reports"))
