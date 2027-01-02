"""Compare ordinary Adaptive and local passage scoring with planning disabled."""
import argparse
import json
from unittest.mock import patch

import adaptive
import evaluate_study
import rerank
import retrieval
import semantic_rank


class Replay:
    """Keep one matched candidate window per question, in memory only."""
    def __init__(self):
        self.window = None

    def observe(self, before, ranked, final):
        if self.window is None:
            self.window = (before[:5], ranked[:5], final[:5])

    def measure(self, case):
        window, self.window = self.window, None
        if not window:
            return None
        scores = {}
        for label, hits in zip(("original", "encoder", "diverse"), window):
            duplicates = sum(any(retrieval.compatible(h["text"], other["text"]) for other in hits[:i])
                             for i, h in enumerate(hits))
            scores[label] = dict(top=evaluate_study.recall(case, hits[:1]),
                                 five=evaluate_study.recall(case, hits), duplicates=duplicates)
        return scores


def run(variant):
    with patch.object(rerank, "URL", ""), patch.object(semantic_rank, "LOCAL", False):
        if variant == "baseline":
            result = evaluate_study.run("all", "qwen3:4b", adaptive)
        else:
            replay = Replay()
            with semantic_rank.enabled(replay.observe):
                result = evaluate_study.run("all", "qwen3:4b", adaptive, replay.measure)
            if not any(r.get("replay") for r in result["cases"]):
                raise ValueError("No cross-encoder calls recorded")
    return dict(result, variant=variant, planning=False)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("variant", choices=["baseline", "cross"])
    print(json.dumps(run(parser.parse_args().variant), indent=2))
