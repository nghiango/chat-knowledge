"""Render a saved Markdown evaluation without accessing documents or models."""
import json
import sys


def describe(row, mode):
    check = row[mode]
    if check["passed"]:
        return "Pass"
    if check["status"] == "insufficient_evidence":
        return "Declined"
    if not row["markers"]:
        return "Check abstention"
    notes = []
    for key, label in [("missing", "Missing"), ("uncited", "Uncited")]:
        if check[key]:
            values = [row["markers"][i].replace("|", " or ") for i in check[key]]
            notes.append(label + " " + ", ".join("`" + value + "`" for value in values))
    if check["invalidCitations"]:
        notes.append("Check source range")
    return " / ".join(notes) or "Review"


def render(report):
    rows, metrics = report["cases"], report["metrics"]
    print("# Markdown evaluation · v1.28\n")
    print(f'{report["documents"]} Markdown files · {report["generation"]} · {report["embedding"]}\n')
    print(f'{metrics["answerable"]} study questions · {metrics["unanswerable"]} fictional deployments'
          f' · {metrics["skipped"]} skipped\n')
    print("A pass requires the expected concepts in the answer and cited passages, with traceable source text."
          " A fictional deployment requires a clean abstention. Retrieval ranks come from a separate search.\n")
    print("| Topic | Top 5 | Classic | Agentic |\n| --- | ---: | ---: | ---: |")
    for topic in dict.fromkeys(row["topic"] for row in rows):
        cases = [r for r in rows if r["topic"] == topic and "rank" in r]
        counts = [sum(bool(r["rank"] and r["rank"] <= 5) for r in cases)]
        counts.extend(sum(r[mode]["passed"] for r in cases) for mode in ("classic", "agentic"))
        print("|", topic, "|", " | ".join(f"{n}/{len(cases)}" for n in counts), "|")
    if any(r.get("classic", {}).get("steps") for r in rows):
        print("\n## Evidence coverage before generation\n")
        print("Counts show how many study questions contained every expected pattern at least once in"
              " a single step. A question may have several searches or use a direct answer.\n")
        print("| Mode | Retrieved | Eligible | Supplied to generation | Final pass |")
        print("| --- | ---: | ---: | ---: | ---: |")
        for mode in ("classic", "agentic"):
            known = [r for r in rows if "rank" in r]
            for_stage = [sum(any(step["event"] == stage and step.get("matched") == len(r["markers"])
                                 for step in r[mode]["steps"]) for r in known)
                         for stage in ("retrieved", "eligible", "context")]
            print("|", mode, "|", " | ".join(map(str, for_stage)), "|", metrics[mode]["passed"], "|")
    print("\n## Individual checks\n")
    print("A dash means no matching result in the top ten. Missing and uncited entries show the"
          " expected patterns. A probe asks about a fictional deployment.\n")
    print("| Question | Rank | Classic | Agentic |\n| --- | ---: | --- | --- |")
    for row in rows:
        if row.get("skipped"):
            print("|", row["question"], "| Skipped | | |")
            continue
        rank = (row["rank"] or "—") if row["markers"] else "Probe"
        print("|", row["question"], "|", rank, "|", describe(row, "classic"), "|", describe(row, "agentic"), "|")
    print("\nPattern matching can miss paraphrases or reward misleading answers."
          " See the [JSON report](markdown.json) for timings, search counts and exact patterns.")


if __name__ == "__main__":
    render(json.load(sys.stdin))
