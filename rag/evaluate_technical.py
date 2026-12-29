"""Read-only checks against an existing Java study library. No chat turns are saved."""
import argparse
import re
import sys
import answers
import agent
import vectors

# Concept markers test retrieval and answer coverage, not semantic correctness.
CASES = {
    "Java": r"bytecode|java platform|java applications|programming language",
    "JMM": r"shared memory|memory writes|visibility",
    "PECS": r"producer\s+extends,?\s+consumer\s+super",
    "producer": r"(send|publish)\w* (a single event|messages|events)",
    "Kafka producer": r"topic partitions|messages to (?:a )?(?:kafka )?topics?",
    "JVM": r"bytecode|java virtual machine",
    "volatile": r"visibility|memory ordering",
    "happens-before": r"visible|visibility|ordering",
    "dependency injection": r"dependent objects|dependencies|inversion of control",
    "transaction isolation": r"concurrent transactions|concurrency|dirty read",
    "garbage collection": r"unreachable|reclaim|no longer reachable",
}


DEEP_CASES = {
    "How does the Java Memory Model guarantee visibility between threads?":
        (r"happens.before", r"visib|observ"),
    "Why should I use extends for producers and super for consumers?":
        (r"extends", r"super", r"read", r"writ"),
}


AGENT_CASES = {
    "How do Kafka producers avoid duplicate messages when retrying?":
        (r"producer id|pid", r"sequence"),
    "What is the difference between volatile and synchronized in Java?":
        (r"visibil", r"mutual exclusion|monitor"),
    "Why does Java use both JDK and JRE?":
        (r"develop|compil", r"runtime|execut"),
    "What is the difference between ArrayList and LinkedList?":
        (r"array", r"doubly.linked"),
}


def evaluate(collection, engine=answers):
    totals = [0, 0, 0]
    for topic, pattern in CASES.items():
        query = "What is " + topic + "?"
        hits = vectors.search(query, 10, collection=collection)
        rank = next((i for i, hit in enumerate(hits, 1)
                     if re.search(pattern, " ".join(hit["text"].split()), re.I)), None)
        result = engine.answer(query, 5, collection=collection)
        supported = bool(result["sources"] and re.search(pattern, result["answer"], re.I))
        print(f"{topic:24} rank {rank or '-'}  cited concept {supported}", flush=True)
        totals[0] += rank is not None and rank <= 5
        totals[1] += rank is not None
        totals[2] += supported
    print("Cases", len(CASES), "top 5", totals[0], "top 10", totals[1], "cited concepts", totals[2])
    passed = totals[0] == totals[2] == len(CASES)
    for query, patterns in DEEP_CASES.items():
        result = engine.answer(query, 5, collection=collection)
        matched = (any(hit.get("section") for hit in result["sources"]) and
                   all(re.search(pattern, result["answer"], re.I) for pattern in patterns))
        print(query, "explanation and section", matched, flush=True)
        passed = passed and matched
    if engine is agent:
        for query, patterns in AGENT_CASES.items():
            result = engine.answer(query, 5, collection=collection)
            matched = bool(result["sources"] and
                           all(re.search(pattern, result["answer"], re.I) for pattern in patterns))
            print(query, "searches", result["searches"], "cited concepts", matched, flush=True)
            passed = passed and matched
    return passed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collection")
    parser.add_argument("--agentic", action="store_true")
    args = parser.parse_args()
    sys.exit(0 if evaluate(args.collection, agent if args.agentic else answers) else 1)
