"""Opt-in evidence planning. Keep ordinary Adaptive and its saved preferences unchanged."""
import adaptive


def answer(query, limit, history=None, collection=None, publish=None, *, trace=None):
    result = adaptive.answer(query, limit, history, collection, publish, trace=trace, planning=True)
    return dict(result, mode="planned")
