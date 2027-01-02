"""Generate first, then judge the same answers locally. Private text lives only in memory."""
import json
import sys

import evaluate_adaptive
import runtime

JUDGE = "qwen3:8b"


def compare():
    if JUDGE not in runtime.diagnostics(runtime.EMBED_MODEL)["chatChoices"]:
        raise ValueError(f"Semantic evaluation requires the local {JUDGE} judge")
    pending = {}

    def capture(question, result, trace):
        pending[runtime.chat_model(), question] = (result, trace.pool)

    report = evaluate_adaptive.compare(capture=capture)
    report["judge"] = JUDGE
    # Keep large model swaps out of the timed answer pipeline.
    import semantic_review
    with runtime.using_model(JUDGE):
        for model, run in report["runs"].items():
            for i, row in enumerate(run["cases"], 1):
                result, pool = pending.pop((model, row["question"]))
                row["semantic"] = semantic_review.review(row, result, pool)
                print(model, i, row["topic"], row["semantic"]["outcome"], file=sys.stderr, flush=True)
            run["semanticMetrics"] = semantic_review.summarize(run["cases"])
    return report


if __name__ == "__main__":
    print(json.dumps(compare(), indent=2))
