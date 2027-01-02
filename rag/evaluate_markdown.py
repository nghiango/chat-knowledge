"""Read-only evaluation of Markdown study notes. Keep answer and passage text out of reports."""
from contextlib import closing, contextmanager
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import sys
import tempfile
from time import perf_counter
from unittest.mock import patch
from urllib.error import URLError

import agent
import answers
import diagnostics
import runtime
import sections
import vectors

# Expected concepts are regex alternatives, never sent to either engine.
CASES = {
    "Java": [
        ("Why must Java objects that compare equal return the same hashCode?", r"equal", r"hash.?code", r"bucket|hashmap|hashset|hash.based|contract"),
        ("What happens if a Java try-with-resources block and close both throw exceptions?", r"suppress", r"primary|original|first|body|main exception"),
        ("Why should a Java thread call wait inside a loop?", r"spurious|wake.?up", r"condition|predicate|recheck"),
        ("How does a Java ThreadLocal cause leaks in a thread pool?", r"reus|long.lived|pooled", r"remove|retain|clean|leak"),
        ("What does Java type erasure do to generic types at runtime?", r"compil|runtime", r"bound|object|raw type|remov|eras"),
    ],
    "Spring": [
        ("Why can Spring transaction advice be bypassed by a call within the same bean?", r"prox", r"self.invoc|internal|same (?:bean|class|object)|direct|this\b"),
        ("Which exceptions trigger Spring transaction rollback by default?", r"unchecked|runtimeexception|runtime exception", r"error|checked exception"),
        ("How does Spring resolve ambiguous injection with @Qualifier?", r"bean|candidate", r"name|match|narrow|filter|specif"),
        ("What does Spring Boot conditional auto-configuration check before creating a bean?", r"condition", r"classpath|missingbean|existing bean|presence|absen"),
        ("Why can a Spring singleton keep reusing the same injected prototype instance?", r"creat|instantiat|initializ", r"once|single instance|same instance|only one"),
    ],
    "Kafka": [
        ("What happens to idle Kafka consumers when a group has more members than partitions?", r"idle|unassigned|no partitions|nothing|no messages", r"partition"),
        ("How does Kafka partitioning by key affect ordering?", r"same partition|within a partition|per.partition", r"order"),
        ("Why can a Kafka consumer process a record twice after a crash?", r"offset|commit", r"replay|re.process|redeliver|again|duplicat"),
        ("How does the transactional outbox address Kafka dual writes?", r"same transaction|atomic|single transaction", r"relay|publish|cdc|poll"),
        ("Where should a Kafka consumer send a poison message after exhausting retries?", r"dead.letter|\bdlt\b|\bdlq\b", r"topic|queue"),
    ],
    "Redis": [
        ("Why does a Redis Lua script prevent races between a check and an update?", r"atomic", r"interleav|interrupt|block|single|other (?:client|command)"),
        ("How can a Redis sorted set implement a leaderboard?", r"score", r"rank|zrev|zrange|order"),
        ("Why add random jitter to Redis cache expiration times?", r"expir|ttl", r"stampede|herd|same time|simultaneous|synchroniz|spread"),
        ("What does Redis SET NX do when the key already exists?", r"not set|doesn.t set|fails?|nil|null|only if|unchanged|not overwrite"),
        ("How do Redis RDB snapshots differ from AOF persistence?", r"snapshot|point.in.time", r"append|log|write command"),
    ],
}
# Each negative probe is used only if the named installation is absent.
UNKNOWN = {
    "Java": ("What heap size is configured for Java service Vireo-7419?", "Vireo-7419"),
    "Spring": ("Which profile runs on Spring deployment Alder-8624?", "Alder-8624"),
    "Kafka": ("How many partitions does the Kafka topic Petrel-9176 have?", "Petrel-9176"),
    "Redis": ("What is the Redis memory limit for cluster Elm-5382?", "Elm-5382"),
}


@contextmanager
def snapshot():
    root = vectors.ROOT
    with tempfile.TemporaryDirectory() as tmp:
        dest = Path(tmp)
        with closing(sqlite3.connect((root/vectors.DATABASE).as_uri()+"?mode=ro", uri=True)) as src, \
                closing(sqlite3.connect(dest/vectors.DATABASE)) as db:
            src.backup(db)
        with patch.object(vectors, "ROOT", dest), closing(vectors.connect()) as db:
            docs = {}
            for key, revision in db.execute("SELECT DISTINCT document_id,revision FROM vectors WHERE model=?",
                                            (vectors.MODEL,)):
                folder = root/key
                if folder.parent != root or folder.is_symlink() or not (folder/"content").is_file():
                    continue
                try:
                    name = (folder/"name").read_text()
                    if not name.casefold().endswith(".md"):
                        continue
                    data = (folder/"chunks.json").read_bytes()
                except FileNotFoundError:
                    continue
                if hashlib.sha256(data).hexdigest() != revision:
                    continue
                chunks = json.loads(data)
                path = dest/key
                path.mkdir()
                (path/"name").write_text(name)
                (path/"chunks.json").write_bytes(data)
                (path/"content").touch()
                if (folder/"relativeFolder").is_file():
                    (path/"relativeFolder").write_bytes((folder/"relativeFolder").read_bytes())
                docs[key] = (name, sections.Document(chunks))
            if not docs:
                raise ValueError("No current Markdown documents in the active index")
            yield docs


def matches(text, patterns):
    clean = " ".join(text.replace("`","").replace("*","").split())
    return {i for i, pattern in enumerate(patterns) if re.search(pattern, clean, re.I)}


def valid(hit, docs):
    doc = docs.get(hit.get("documentId"))
    index = hit.get("chunkIndex")
    lo, hi = hit.get("contextStart", index), hit.get("contextEnd", index)
    if not (doc and doc[0] == hit.get("filename") and all(type(i) is int for i in (lo,index,hi))
            and 0 <= lo <= index <= hi < len(doc[1].ends)):
        return False
    source = doc[1]
    span = " ".join(source.text[source.offsets[lo]:source.ends[hi]].split())
    return bool(hit["text"].strip()) and all(" ".join(line.split()) in span
                                           for line in hit["text"].splitlines() if line.strip())


def grade(result, patterns, docs):
    answer = result.get("answer") or ""
    sources = result["sources"]
    actual = matches(answer, patterns)
    support, invalid = set(), []
    for i, hit in enumerate(sources, 1):
        if valid(hit, docs):
            support.update(matches(hit["text"], patterns))
        else:
            invalid.append(i)
    abstained = result["status"] == "insufficient_evidence" and not sources and not answer.strip()
    wanted = set(range(len(patterns)))
    passed = (result["status"] == "answered" and not invalid and wanted <= actual & support
              if patterns else abstained)
    return dict(status=result["status"], passed=passed, missing=sorted(wanted-actual),
                uncited=sorted(actual-support), invalidCitations=invalid, citations=len(sources),
                searches=result.get("searches", 1))


class CoverageTrace(diagnostics.Trace):
    """Measure marker loss without feeding expected concepts into the engines."""

    def __init__(self, question, patterns):
        super().__init__(question)
        self.patterns = patterns

    def observe(self, event, passages=()):
        super().observe(event, passages)
        if passages and self.patterns:
            covered = set().union(*(matches(h["text"], self.patterns) for h in passages))
            self.steps[-1]["matched"] = len(covered)

    def record(self, phrase, candidates, accepted):
        super().record(phrase, candidates, accepted)
        self.observe("retrieved", candidates)
        self.observe("eligible", accepted)


def run_mode(engine, question, patterns, docs, *, capture=None):
    start = perf_counter()
    for attempt in range(2):
        trace = CoverageTrace(question, patterns)
        try:
            result = engine.answer(question, 5, trace=trace)
            break
        except (TimeoutError, URLError) as error:
            if attempt or not isinstance(getattr(error, "reason", error), TimeoutError):
                raise
            print("Retrying timed-out question", engine.__name__, question, file=sys.stderr, flush=True)
    if capture is not None:
        capture(question, result, trace)
    return dict(grade(result, patterns, docs), ms=round((perf_counter()-start)*1000),
                retried=bool(attempt), steps=trace.steps, routing=trace.routing)


def report():
    rows = []
    with snapshot() as docs:
        corpus = [doc.text for _, doc in docs.values()]
        print(len(docs), "Markdown documents", file=sys.stderr, flush=True)
        for topic, cases in CASES.items():
            negative, sentinel = UNKNOWN[topic]
            for q, *patterns in cases + [(negative,)]:
                row = dict(topic=topic, question=q, markers=patterns)
                rows.append(row)
                available = (any(len(matches(text, patterns)) == len(patterns) for text in corpus)
                             if patterns else not any(sentinel.casefold() in t.casefold() for t in corpus))
                if not available:
                    row["skipped"] = True
                    print("Skipped", q, file=sys.stderr, flush=True)
                    continue
                if patterns:
                    hits = vectors.search(q, 10)
                    row["rank"] = next((i for i, h in enumerate(hits, 1)
                                        if len(matches(h["text"], patterns)) == len(patterns)), None)
                for name, engine in (("classic", answers), ("agentic", agent)):
                    row[name] = run_mode(engine, q, patterns, docs)
                print(len(rows), topic, row.get("rank"), row["classic"]["passed"], row["agentic"]["passed"],
                      file=sys.stderr, flush=True)
        return dict(documents=len(docs), embedding=vectors.MODEL, generation=runtime.chat_model(),
                    metrics=summarize(rows), cases=rows)


def summarize(rows):
    known = [r for r in rows if "rank" in r]
    unknown = [r for r in rows if not r["markers"] and not r.get("skipped")]
    metrics = dict(answerable=len(known), unanswerable=len(unknown), skipped=len(rows)-len(known)-len(unknown),
                   top1=sum(r["rank"] == 1 for r in known),
                   top5=sum(bool(r["rank"] and r["rank"] <= 5) for r in known),
                   top10=sum(bool(r["rank"]) for r in known))
    for mode in ("classic", "agentic"):
        metrics[mode] = dict(passed=sum(r[mode]["passed"] for r in known),
                             abstained=sum(r[mode]["passed"] for r in unknown),
                             falseAbstentions=sum(r[mode]["status"] == "insufficient_evidence" for r in known),
                             invalidCitations=sum(len(r[mode]["invalidCitations"]) for r in known+unknown))
    return metrics


if __name__ == "__main__":
    result = report()
    print(result["metrics"], file=sys.stderr)
    print(json.dumps(result, indent=2))
