"""Summarize the single-attempt comparison without exposing answers or source passages."""
import json
import sys
from collections import Counter


def render(report):
    print("# Generation comparison · v1.28\n")
    print(f'{report["documents"]} Markdown documents · {report["embedding"]}\n')
    print("Each model receives the same retrieved excerpts for each question and one generation attempt."
          " This excludes direct extraction, planner searches and answer retries.\n")
    print("| Model | Study passes | Explicit probe refusals | Median time |")
    print("| --- | ---: | ---: | ---: |")
    for model, run in report["runs"].items():
        cases = run["cases"]
        probes = sum(row["probe"] for row in cases)
        print(f'| {model} | {run["passed"]}/{len(cases)-probes} | {run["correctDeclines"]}/{probes}'
              f' | {run["medianMs"]/1000:.2f} s |')
    print("\n## Study questions by outcome\n")
    print("| Model | Passed | Missing concepts or citation issues | Declined | Verification | Grounding | Invalid JSON | No context |")
    print("| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |")
    for model, run in report["runs"].items():
        counts = Counter(row["status"] for row in run["cases"] if not row["probe"] and not row["passed"])
        print("|", model, "|", run["passed"], "|", " | ".join(str(counts[k]) for k in
              ("answered", "declined", "verification", "grounding", "invalid_json", "empty_context")), "|")
    print("\nVerification includes drafts without usable exact quotes. Grounding checks recognized facts against"
          " cited evidence. Only an explicit refusal passes a probe. A blocked draft does not count as a refusal."
          " Timing includes generation and validation, excluding retrieval. See [per-question results](generation.json).")


if __name__ == "__main__":
    render(json.load(sys.stdin))
