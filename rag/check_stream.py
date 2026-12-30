"""Integration checks invoked by smoke.sh against its temporary library."""
import json
import sys
import os
import time
from urllib.request import Request, urlopen

BASE = os.getenv("CHECK_API", "http://127.0.0.1:5173/api")


def request(path, payload=None, method=None):
    body = json.dumps(payload).encode() if payload is not None else None
    return urlopen(Request(BASE + path, data=body, method=method,
                           headers={"Content-Type": "application/json"}), timeout=200)


def check():
    with request("/chats", method="POST") as response:
        chat = "/chats/" + json.load(response)["summary"]["id"]
    query = dict(query="How do honeybees help plants produce seeds?", expectedTurns=0)
    with request(chat + "/messages/stream", query) as stream:
        assert json.loads(stream.readline())["type"] == "retrieving"
        with request(chat + "/generation", method="DELETE") as stopped:
            assert stopped.status == 204
        assert not any(json.loads(line)["type"] == "complete" for line in stream)
    with request(chat) as response:
        assert not json.load(response)["turns"]
    with request(chat + "/messages/stream", query) as stream:
        events = [json.loads(line) for line in stream]
    assert sum(e["type"] == "draft" for e in events) > 1, events
    assert events[-1]["type"] == "complete"
    with request(chat) as response:
        saved = json.load(response)
        assert saved == events[-1]["chat"]
        turn, = saved["turns"]
        assert turn["result"]["diagnostics"]["attempts"][0]["selected"] > 0
        assert turn["result"]["sources"] and "pollen" in turn["result"]["answer"].lower()
        if "CHECK_SECTION" in os.environ:
            assert turn["result"]["sources"][0]["section"] == os.environ["CHECK_SECTION"]
        if "CHECK_FOLDER" in os.environ:
            assert turn["result"]["sources"][0]["relativeFolder"] == os.environ["CHECK_FOLDER"]
    print("Passed stream cancellation, drafts and final cited save")
    if "CHECK_SECTION" in os.environ:
        with request(chat + "/messages/stream", dict(query, expectedTurns=1, mode="agentic", searchBudget=1,
                                                     collection="Field notes")) as stream:
            events = [json.loads(line) for line in stream]
        assert events[-1]["type"] == "complete"
        assert any(e.get("stage") == "review" for e in events)
        with request(chat) as response:
            turn = json.load(response)["turns"][-1]
        result = turn["result"]
        assert turn["collection"] == "Field notes"
        assert len(result["diagnostics"]["attempts"]) == result["searches"]
        assert result["mode"] == "agentic" and result["searches"] == 1
        assert result["diagnostics"]["plan"]["budget"] == 1
        assert result["verification"]["claims"][0]["citations"] == [1]
        assert not result["verification"]["partial"]
        assert any(e.get("stage") == "search" and e["budget"] == 1 for e in events)
        assert result["sources"][0]["section"] == os.environ["CHECK_SECTION"]
        assert "pollen" in result["answer"].lower()
        print("Passed agentic search, review, scoped citations and saved search count")
    good, bad = sys.argv[1:]
    with request("/jobs", [good, bad]) as response:
        assert response.status == 202
    for _ in range(120):
        with request("/jobs") as response:
            states = json.load(response)
        if states == {good: "done", bad: "failed"}:
            print("Passed background batch and isolated failure")
            return
        time.sleep(.25)
    raise AssertionError(states)


if __name__ == "__main__":
    check()
