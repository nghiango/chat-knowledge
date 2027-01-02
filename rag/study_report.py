"""Build local scorecards from study runs without opening the private index."""
from collections import Counter
from datetime import datetime, timezone
import json
from math import ceil
import hashlib
from pathlib import Path
from statistics import median
import sys

import study_cases


STAGES = ("chunking", "retrieval", "ranking", "generation", "verification")


def diagnosis(row):
    """First likely loss, never a causal determination."""
    if row["status"] in ("skipped", "error"):
        return row["status"]
    if row["passed"] is None:
        return "ungraded"
    if row["passed"]:
        return "pass"
    outcome = row["outcome"]
    if outcome in ("invalid citation", "claim support"):
        return "verification"
    if outcome == "generation gap":
        return "generation"
    if outcome in ("source selection", "single document"):
        return "ranking"
    if outcome == "abstention":
        failures = {"grounding_failed", "verification_failed", "review_failed"}
        return "verification" if failures.intersection(row["events"]) else "generation"
    if row["retrieved"] > row["eligible"]:
        return "ranking"
    if row["layout"] == "split" and row["retrieved"] < 1:
        return "chunking"
    return "retrieval"


def metrics(rows):
    attempted = [r for r in rows if r["status"] != "skipped"]
    scored = [r for r in attempted if r["status"] != "error"]
    times = sorted(r["ms"] for r in attempted)
    def total(key):
        return sum(r[key] for r in scored)
    return dict(n=len(attempted), skipped=len(rows)-len(attempted),
                passed=sum(r.get("passed") is True for r in attempted),
                complete=sum(r["complete"] is True for r in scored),
                facts=sum(sum(r["facts"] or []) for r in scored),
                supported=total("supported"), claims=total("claims"), contradicted=total("contradicted"),
                valid=total("valid"), citations=total("citations"),
                retrieved=total("retrieved"), eligible=total("eligible"), measured=len(scored),
                median=median(times) if times else None, p95=times[ceil(.95*len(times))-1] if times else None,
                stages=dict(Counter(diagnosis(r) for r in rows)))


def regressions(run, prior):
    if prior is None:
        return ["First run for this series. No earlier result to compare."]
    changed = [k for k in ("schema", "bank", "corpus", "model", "embedding", "judge", "split")
               if run[k] != prior[k]]
    if changed:
        return ["Comparison withheld because these inputs changed — " + ", ".join(changed)]
    before = {r["id"]: r for r in prior["cases"]}
    lines = ["Previous run · " + prior["timestamp"]]
    for split in sorted({r["split"] for r in run["cases"]}):
        rows = [r for r in run["cases"] if r["split"] == split]
        pairs = [(before[r["id"]], r) for r in rows if r["id"] in before
                 and r.get("passed") is not None and before[r["id"]].get("passed") is not None]
        lines.append(f"**{split}** · {len(pairs)} paired grades out of {len(rows)} cases")
        for name, flag in (("Lost", False), ("Gained", True)):
            ids = [b["id"] for a, b in pairs if b["passed"] is flag and a["passed"] != flag]
            lines.append(f"- {name} — " + (", ".join(ids) or "none"))
        missing = [r["id"] for r in rows if before.get(r["id"], {}).get("passed") is not None
                   and r.get("passed") is None]
        if missing:
            lines.append("- Newly ungraded or unavailable — " + ", ".join(missing))
        if pairs:
            old, new = [metrics(group) for group in zip(*pairs)]
            lines.append(f"- Median answer time changed by {new['median']-old['median']:+.0f} ms")
    return lines


def ratio(a, b):
    return f"{a/b:.1%}" if b else "—"


def render(run, prior=None):
    bank = list(study_cases.cases())
    if hashlib.sha256(json.dumps(bank, sort_keys=True).encode()).hexdigest() != run["bank"]:
        bank = []
    by_id = {c["id"]: c for c in bank}
    lines = [f"# Adaptive generalization benchmark · {run.get('version', 'local')}", "",
             f"{run['timestamp']} · {run['documents']} Markdown files · {run['embedding']} · "
             f"{run['model']} · reviewer {run['judge']}", "",
             "## Regression check", "", *regressions(run, prior), ""]
    for split in sorted({r["split"] for r in run["cases"]}):
        rows = [r for r in run["cases"] if r["split"] == split]
        m = metrics(rows)
        lines += [f"## {split.title()}", "",
                  f"{m['n']} attempted · {m['skipped']} skipped · {m['stages'].get('error',0)} errors · "
                  f"{m['stages'].get('ungraded',0)} ungraded · {m['contradicted']} contradicted claims", "",
                  "| Group | Pass | Complete | Required facts | Retrieved | Eligible | Supported claims | Valid citations | Median / p95 ms |",
                  "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
        groups = [("All", rows)]
        for field in ("topic", "kind"):
            groups.extend((label, [r for r in rows if r[field] == label])
                          for label in sorted({r[field] for r in rows}))
        for label, group in groups:
            s = metrics(group)
            n = s["n"]
            times = f"{s['median']:.0f} / {s['p95']}" if n else "—"
            lines.append(f"| {label} | {s['passed']}/{n} | {s['complete']}/{n} | {s['facts']}/{2*n} | "
                         f"{ratio(s['retrieved'],s['measured'])} | {ratio(s['eligible'],s['measured'])} | "
                         f"{s['supported']}/{s['claims']} | {s['valid']}/{s['citations']} | {times} |")
        lines += ["", "Likely failure stages · " + " · ".join(f"{k} {m['stages'].get(k,0)}" for k in STAGES),
                  "", "| ID | Category | Likely stage | Review | Retrieved / eligible / cited | Time ms |",
                  "| --- | --- | --- | --- | --- | --- |"]
        for r in rows:
            scores = " / ".join(ratio(r[k], 1) for k in ("retrieved","eligible","cited")) if "cited" in r else "—"
            lines.append(f"| {r['id']} | {r['kind']} | {diagnosis(r)} | {r.get('outcome','—')} | {scores} | {r.get('ms','—')} |")
        if split == "development" and bank:
            lines += ["", "### Development cases to inspect", ""]
            for row in rows:
                if row.get("passed") is True:
                    continue
                case = by_id[row["id"]]
                lines.append(f"- **{row['id']}** {case['question']} ({diagnosis(row)})")
                if row.get("facts"):
                    for fact, present in zip(case["facts"], row["facts"]):
                        if not present:
                            lines.append("  - Missing according to reviewer — " + fact)
    lines += ["", "## Interpretation", "",
              "- Retrieved and eligible show mean recall of two literal evidence markers across all searches. "
              "They approximate evidence coverage. Synonyms and incidental matches can mislead.",
              "- Required facts count rubric items stated. Complete requires both. Supported claims measure factual "
              "agreement with citations. Valid citations check indexed locations. Neither establishes external truth.",
              "- Pass requires completeness, claim support and valid citations. Multi-document cases also need two cited documents.",
              "- Skips lack marker coverage. Errors and ungraded cases remain in the pass denominator. "
              "Timing includes retries and excludes the separate reviewer.",
              "- Failure stages are hypotheses. Markers in separate chunks can also indicate distant or unrelated passages."]
    return "\n".join(lines)+"\n"


def publish(raw, target):
    run = json.loads(raw.read_text())
    if not run["cases"] or not any(r.get("passed") is not None for r in run["cases"]):
        raise ValueError("No graded cases. Keeping the previous report.")
    now = datetime.now(timezone.utc)
    run["timestamp"] = now.isoformat(timespec="seconds")
    manifest = Path(__file__).resolve().parent.parent/"web"/"package.json"
    run["version"] = json.loads(manifest.read_text())["version"] if manifest.exists() else "local"
    for row in run["cases"]:
        row["diagnosis"] = diagnosis(row)
    prior = json.loads(target.read_text()) if target.exists() else None
    report = render(run, prior)
    if prior:
        target.with_suffix(".previous.json").write_text(target.read_text())
    temp = target.with_suffix(".md.tmp")
    temp.write_text(report)
    raw.write_text(json.dumps(run, indent=2)+"\n")
    archive = target.parent/"study-history"
    archive.mkdir(exist_ok=True)
    prefix = archive/f"{target.stem}-v{run['version']}-{now.strftime('%Y%m%dT%H%M%S%fZ')}"
    Path(str(prefix)+".json").write_bytes(raw.read_bytes())
    Path(str(prefix)+".md").write_text(report)
    raw.replace(target)
    temp.replace(target.with_suffix(".md"))


if __name__ == "__main__":
    publish(Path(sys.argv[1]), Path(sys.argv[2]))
