"""Render the complete Adaptive comparison from its local JSON report."""
import json
import sys
from pathlib import Path


def compare(model, rows, baseline):
    if not baseline or model not in baseline["runs"]:
        return
    previous = {r["question"]: r for r in baseline["runs"][model]["cases"] if not r["probe"]}
    matched = [r for r in rows if not r["probe"] and r["question"] in previous]
    missed = [r for r in matched if not previous[r["question"]]["passed"]]
    recovered = [r for r in missed if r["passed"]]
    regressions = [r for r in matched if previous[r["question"]]["passed"] and not r["passed"]]
    print(f"\nCompared with v1.23 on {len(matched)} shared study questions, "
          f"{len(recovered)} of {len(missed)} previous misses passed and "
          f"{len(regressions)} previous passes failed. Library contents may have changed.\n")
    for row in missed + regressions:
        outcome = "Recovered" if row["passed"] else "Regression" if row in regressions else "Still missed"
        print(f'- **{outcome}** — {row["question"]}')
    print()


def render(report, baseline=None):
    print("# Adaptive answers · v1.28\n")
    print(f'{report["documents"]} Markdown documents · {report["embedding"]} · {len(report["skipped"])} skipped\n')
    print("The same questions and index snapshot are used for each model. Each request includes"
          " retrieval, generation, verification and any escalation. Times include retries and model loading.\n")
    print("| Model | Study passes | Study refusals | Correct probe refusals | Invalid citations | Median |")
    print("| --- | ---: | ---: | ---: | ---: | ---: |")
    for model, run in report["runs"].items():
        m = run["metrics"]
        print(f'| {model} | {m["passed"]}/{m["study"]} | {m["falseAbstentions"]} | '
              f'{m["correctAbstentions"]}/{m["probes"]} | {m["invalidCitations"]} | {m["medianMs"]/1000:.1f} s |')
    for model, run in report["runs"].items():
        print(f"\n## {model}\n")
        compare(model, run["cases"], baseline)
        print("| Question | Route | Reason | Searches | Result | Time |")
        print("| --- | --- | --- | ---: | --- | ---: |")
        for row in run["cases"]:
            routing = row["routing"]
            outcome = "Pass" if row["passed"] else "Declined" if row["status"] == "insufficient_evidence" else "Review"
            question = row["question"] + (" (probe)" if row["probe"] else "")
            print(f'| {question} | {routing["route"]} | {routing["reason"].replace("_", " ")} | '
                  f'{row["searches"]} | {outcome} | {row["ms"]/1000:.1f} s |')
    print("\nStudy passes check expected concept patterns in both the answer and cited text."
          " A probe requires a clean abstention. These checks can miss paraphrases and cannot establish"
          " factual accuracy. See [the JSON report](adaptive.json) for stage details.")


if __name__ == "__main__":
    path = Path("reports/adaptive-v1.23.json")
    render(json.load(sys.stdin), json.loads(path.read_text()) if path.is_file() else None)
