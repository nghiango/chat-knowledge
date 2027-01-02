"""Summarize paired scores without copying local answers or passages."""
import json
import sys
from pathlib import Path


def compare(model, rows, baseline):
    previous = {r["question"]: r for r in baseline.get("runs", {}).get(model, {}).get("cases", [])}
    attempts = [row for row in rows if any(s["event"] == "alternative_search" for s in row["steps"])]
    recovered = [row for row in attempts if row["routing"]["route"] == "recovery"]
    print(f"\nAlternative searches ran on {len(attempts)} questions. "
          f"Verified excerpts replaced the initial result on {len(recovered)}.\n")
    linked = sum(row["routing"]["reason"] == "complementary" for row in rows)
    conditions = sum(row["routing"]["reason"] == "condition" for row in rows)
    print(f"Verified refinements · {linked} linked explanations and {conditions} explicit conditions.\n")
    stopped = [row for row in rows if row["routing"]["reason"] == "knowledge_gap"]
    rescued = [row for row in rows if row["routing"]["reason"] == "index_match"]
    print(f"Evidence checks stopped {len(stopped)} requests before generation, "
          f"including {sum(r['probe'] for r in stopped)} unsupported probes. "
          f"Requests with additional index evidence · {len(rescued)}.\n")
    if previous:
        print("Changes against the saved v1.27 run on shared questions. Source content and model output can vary.\n")
        for name, score in (("Pattern", lambda r: r["passed"]), ("Semantic", lambda r: r["semantic"]["passed"])):
            changes = []
            for row in rows:
                old = previous.get(row["question"])
                if not old or row["probe"] or score(old) == score(row):
                    continue
                label = "Ungraded in one run" if None in (score(row), score(old)) else (
                    "Gained" if score(row) else "Lost")
                changes.append(f'  - {label} — {row["question"]}')
            print(f'- **{name}** · {len(changes)} changed')
            for change in changes:
                print(change)
        print()


def render(report, baseline=None):
    print("# Semantic evaluation · v1.28\n")
    print(f'{report["documents"]} Markdown documents · {report["embedding"]} · '
          f'{report["judge"]} reviewer · {len(report["skipped"])} skipped\n')
    if report.get("recheck"):
        print(report["recheck"] + "\n")
    print("Both grades use the same generated answer. Semantic passes require a complete answer, "
          "valid citation locations and support for every checked claim. Ungraded cases remain in the study denominator. "
          "Unsupported questions are scored separately by exact abstention.\n")
    print("| Answer model | Pattern | Semantic | Ungraded | Claims supported | Correct abstentions | Invalid citations |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
    for model, run in report["runs"].items():
        m, s = run["metrics"], run["semanticMetrics"]
        print(f'| {model} | {m["passed"]}/{m["study"]} | {s["passed"]}/{s["study"]} | {s["ungraded"]} | '
              f'{s["supported"]}/{s["claims"]} | {m["correctAbstentions"]}/{m["probes"]} | {m["invalidCitations"]} |')
    print("\n## How to interpret failures\n")
    print("- **Retrieval gap** means the sampled eligible excerpts lacked a complete explanation. Relevant text may still exist elsewhere.")
    print("- **Source selection** means the excerpts cover the criterion but the final citations appear incomplete.")
    print("- **Generation gap** means the cited text covers the criterion but the answer appears incomplete.")
    print("- **Abstention** means the system declined despite potentially sufficient excerpts.")
    print("- **Claim support** means one or more claims appeared unsupported or contradicted. Claim numbers and citation positions are in the JSON.")
    print("- **Paraphrase** means a semantic pass missed by the pattern check. **Ungraded** means review could not finish reliably.")
    print("\nModel judgments can be wrong. The reviewer checks only the submitted citations for claim support. "
          "Error attribution uses up to ten distinct excerpts and is an estimate. See [claim details](semantic.json).")
    for model, run in report["runs"].items():
        print(f"\n## {model}\n")
        compare(model, run["cases"], baseline or {})
        print("| Question | Pattern | Review | Claims supported | Missing ideas | Retrieval action |")
        print("| --- | --- | --- | ---: | --- | --- |")
        for row in run["cases"]:
            s = row["semantic"]
            checks = s["claims"]
            count = str(sum(c["verdict"] == "supported" for c in checks)) + "/" + str(len(checks)) if checks else "—"
            original = "Pass" if row["passed"] else "Miss"
            label = s["outcome"].capitalize()
            if s.get("error"):
                label += " (" + s["error"] + ")"
            missing = [idea for idea, present in zip(s.get("criteria", []), s.get("requirements", []))
                       if not present]
            details = " · ".join(missing) or "—"
            searched = any(step["event"] == "alternative_search" for step in row["steps"])
            route = "Accepted" if row["routing"]["route"] == "recovery" else "No replacement" if searched else "—"
            route = {"complementary": "Linked steps", "condition": "Explicit condition",
                     "knowledge_gap": "Stopped before generation", "index_match": "Additional index match"}.get(
                row["routing"]["reason"], route)
            print(f'| {row["question"]} | {original} | {label} | {count} | {details} | {route} |')


if __name__ == "__main__":
    baseline = Path("reports/semantic-v1.27.json")
    render(json.load(sys.stdin), json.loads(baseline.read_text()) if baseline.is_file() else None)
