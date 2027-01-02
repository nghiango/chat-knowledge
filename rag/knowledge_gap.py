"""Request-local coverage checks. Only scan rows already scoped by revision and collection."""
import re

import ranking
import sections
import recovery
import understanding


IGNORE = set("explain describe please tell give show should would could can must does happens use "
             "inside call add keep work works when where difference between same".split())


def concepts(question):
    codes = ranking.identifiers(question)
    if codes and len(codes) <= 5:
        return [(code, (code,)) for code in codes], "identifier"
    literals = re.findall(r"`([A-Za-z_]\w{1,48})`", question)
    if literals and len(literals) <= 5:
        return [(term, (term,)) for term in literals], "literal"
    terms = [t for t in ranking.terms(question) if t not in IGNORE and len(t) > 1]
    # A loop around Object.wait needs evidence about the guard, not just thread states.
    if ("wait" in terms and {"loop", "while"} & set(terms) and {"java", "thread", "object"} & set(terms)
            and re.match(r"^(why|how)\b", question, re.I)):
        return [("wait", ("wait", "waiting")), ("condition recheck",
                ("recheck", "rechecks", "rechecking", "predicate", "condition loop", "guarded block")),
                ("wake-up behavior", ("spurious", "wakeup", "wake up", "notify", "notifyall",
                                      "signalall", "notification", "awakened"))], "guarded_wait"
    groups = []
    for term in terms:
        variants = next((g for g in recovery.ALIASES if term in g), (term,))
        if term in understanding.ALIASES:
            variants = (*variants, understanding.ALIASES[term])
        if not any(term in g for _, g in groups):
            groups.append((term, variants))
    return groups[:6], "terms"


def document(hit):
    return dict(documentId=hit["documentId"], filename=hit["filename"],
                relativeFolder=hit.get("relativeFolder", ""), chunkIndex=hit["chunkIndex"])


class Audit:
    def __init__(self, query):
        self.query = query
        self.groups, self.kind = concepts(query)
        self.count = None
        self.present = set()
        self.related = []
        self.fail = False
        self.selected = False
        self.alternatives = []
        self.rescued = False

    def scan(self, db, rows, ids):
        # Use the existing lexical index. Do not hold passages in diagnostics.
        self.count = len({h["documentId"] for h in rows})
        if not rows or not self.groups:
            return
        eligible = dict(zip(ids, rows))
        complete = set(eligible)
        for name, variants in self.groups:
            expression = " OR ".join('"' + term.replace('"', '""') + '"' for term in variants)
            matched = {i for (i,) in db.execute("SELECT rowid FROM passages WHERE passages MATCH ?",
                                                (expression,)) if i in eligible}
            if self.kind == "identifier":
                matched = {i for i in matched if name in ranking.identifiers(eligible[i]["text"])}
            if matched:
                self.present.add(name)
            complete &= matched
        seen = set()
        for i, row in eligible.items():
            if i not in complete or not row["filename"].casefold().endswith(".md"):
                continue
            if row["documentId"] not in seen and len(self.related) < 3:
                self.related.append(document(row))
                seen.add(row["documentId"])
            if (self.kind != "terms" and len(self.alternatives) < 3 and self.covers(row)
                    and ranking.evidence(self.query, row) in ranking.ACCEPTED):
                self.alternatives.append(row)

    def covers(self, hit):
        text = ranking.normalize(hit["text"])
        if self.kind == "identifier":
            return all(name in ranking.identifiers(text) for name, _ in self.groups)
        if self.kind == "guarded_wait":
            # Ignore generic discussions of lock acquisition without an actual guard.
            if not re.search(r"\b(?:predicate|condition|guard)\b", text):
                return False
        return bool(self.groups) and all(any(recovery.contains(text, term) for term in variants)
                                         for _, variants in self.groups)

    def spans(self, hits):
        """Find one or two contiguous complete sentences covering all required concepts."""
        for hit in hits:
            text = hit["text"]
            _, fences = sections.boundaries(text)
            pos = 0
            for block in re.split(r"(\n[ \t]*\n)", text):
                start, pos = pos, pos + len(block)
                if (not block.strip() or block.lstrip().startswith(("#", "|", ">", "<"))
                        or any(a < pos and b > start for a, b in fences)):
                    continue
                previous = ""
                for sentence in re.split(r"(?<=[.!?])\s+", " ".join(block.split())):
                    current = sentence if self.covers(dict(text=sentence)) else (previous+" "+sentence).strip()
                    previous = sentence
                    if (len(current) <= 500 and current.endswith((".", "!"))
                            and self.covers(dict(text=current))):
                        yield current, hit
                        break

    def before(self, hits):
        if self.count is None:
            return False
        self.selected = any(self.covers(h) for h in hits)
        if self.kind == "guarded_wait" and not self.selected:
            self.alternatives = [h for h in self.alternatives if any(self.spans([h]))]
        if not self.selected and self.alternatives:
            hits[:] = self.alternatives
            self.rescued = self.selected = True
        # Ordinary vocabulary can be paraphrased. Keep the normal recovery path available.
        self.fail = self.count == 0 or (not self.selected and self.kind in ("identifier", "literal", "guarded_wait"))
        return self.fail

    def explain(self, pool, steps):
        if self.count is None:
            return None
        missing = [name for name, _ in self.groups if name not in self.present]
        found = self.selected or any(self.covers(h) for h in pool)
        if not self.count:
            kind = "empty_scope"
        elif not found and self.related:
            kind = "retrieval"
        elif not found and missing:
            kind = "missing"
        elif not found and self.groups:
            kind = "fragmented"
        elif any(s["event"] in {"grounding_failed", "verification_failed", "review_failed"} for s in steps):
            kind = "verification"
        else:
            kind = "unverified"
        return dict(kind=kind, indexedDocuments=self.count, missing=missing, topic=self.kind,
                    concepts=[name for name, _ in self.groups], related=self.related)
