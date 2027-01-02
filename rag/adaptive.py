"""Choose a verified answer path without persisting or streaming a discarded draft."""
from time import monotonic

import agent
import answers
import claims
import completeness
import diagnostics
import evidence_plan
import knowledge_gap
import presentation
import recovery
import refinement
import understanding


def escalation(question, result, pool):
    if result["status"] == "clarification_needed":
        return None
    if result["status"] != "answered":
        return "insufficient" if pool else "no_evidence"
    if claims.conflicts(result["answer"], result["sources"], pool):
        return "conflict"
    if (result.get("verification") or {}).get("partial"):
        return "partial"
    if any(s.get("structure") for s in result["sources"]) or presentation.format_instruction(question):
        return None
    signals = diagnostics.assess(question, result["sources"])
    if signals["missingParts"] or signals["level"] == "low":
        return "weak_coverage"
    if presentation.intent(question) == "reason" and len(result["answer"].split()) < 12:
        return "short_explanation"
    return None


def answer(query, limit, history=None, collection=None, publish=None, *, trace=None, planning=False):
    trace = trace or diagnostics.Trace(query)
    deadline = monotonic() + 175
    if understanding.parts(query) or understanding.pair(query):
        route, reason = "agentic", "multi_part"
    else:
        if planning and not history:
            previous = len(trace.pool)
            planned = evidence_plan.attempt(query, collection, trace, deadline, publish)
            if planned:
                trace.routing = dict(route="planned", reason="related_facts")
                return dict(planned, mode="adaptive", searches=len(trace.attempts))
            # Keep diagnostics, but don't use discarded planning evidence for later drafts.
            del trace.pool[previous:]
        trace.markdown_context = not history
        if not history and not presentation.format_instruction(query):
            trace.audit = knowledge_gap.Audit(query)
        trace.phase("classic")
        if publish:
            publish(dict(type="routing", route="classic"))
        # Do not forward a provisional draft that could be replaced on escalation.
        first = answers.answer(query, limit, history, collection, trace=trace)
        if trace.audit and trace.audit.rescued:
            trace.routing = dict(route="classic", reason="index_match")
            return dict(first, mode="adaptive", searches=len(trace.attempts))
        if trace.audit and trace.audit.fail:
            trace.routing = dict(route="classic", reason="knowledge_gap")
            return dict(first, mode="adaptive", searches=len(trace.attempts))
        reason = escalation(query, first, trace.pool)
        if (not history and reason not in ("conflict", "partial")
                and first["status"] in ("answered", "insufficient_evidence")
                and not presentation.format_instruction(query)
                and not any(h.get("structure") for h in first["sources"])):
            improved = completeness.review(query, first, collection, trace, deadline, publish) if trace.pool else None
            candidate = improved or first
            refined = refinement.refine(query, candidate, trace, deadline, publish)
            if refined:
                trace.routing = dict(route="refined", reason="complementary" if len(refined["verification"]["claims"]) > 1 else "condition")
                return dict(refined, mode="adaptive", searches=len(trace.attempts))
            recovered = recovery.recover(query, candidate, collection, trace, deadline, publish)
            if recovered:
                cause = "incomplete" if candidate.get("answer") else "recovered"
                trace.routing = dict(route="recovery", reason=cause)
                return dict(recovered, mode="adaptive", searches=len(trace.attempts))
            if improved:
                trace.routing = dict(route="focused", reason="missing_detail")
                return dict(improved, mode="adaptive", searches=len(trace.attempts))
        if not reason or reason == "no_evidence":
            trace.routing = dict(route="classic", reason=reason or "accepted")
            return dict(first, mode="adaptive", searches=len(trace.attempts))
        route = "escalated"
    trace.routing = dict(route=route, reason=reason)
    if publish:
        publish(dict(type="routing", route=route))
    if deadline - monotonic() < 10:
        trace.routing["reason"] = "timeout"
        return dict(status="insufficient_evidence", answer=None, sources=[], mode="adaptive",
                    searches=len(trace.attempts))
    trace.stage = "retrieval"
    result = agent.answer(query, limit, history, collection, publish, trace=trace, deadline=deadline)
    if trace.plan is not None:
        trace.plan["searches"] = result.get("searches", 0)
    return dict(result, mode="adaptive", searches=len(trace.attempts))
