"""Compare the same current documents as saved and freshly parsed in disposable indexes."""
import argparse
import json
from evaluate_models import embedding


def compare(full=False):
    before = embedding(full=full)
    after = embedding(rebuild=True, full=full)
    if before["sample"] != after["sample"]:
        raise ValueError("Library changed between runs")
    return dict(saved=before, rebuilt=after)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--full", action="store_true")
    print(json.dumps(compare(cli.parse_args().full), indent=2))
