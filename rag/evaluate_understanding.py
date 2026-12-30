"""Read-only conversational checks using the Java study library. No chat is saved."""
import agent
import answers


def check():
    for engine in (answers, agent):
        redis = dict(query="Redis use cases")
        redis["answer"] = engine.answer(redis["query"], 5)["answer"]
        third = engine.answer("Explain the third one", 5, [redis])
        assert third["sources"] and "rate" in third["answer"].lower(), third["status"]
        assert any("rate limiting" in source["text"].lower() for source in third["sources"])
        assert engine.answer("Explain the third one", 5)["status"] == "clarification_needed"
        print(engine.__name__, "scoped ordinal and clarification passed", flush=True)
    history = [dict(query="What is PECS?", answer=agent.answer("What is PECS?", 5)["answer"])]
    code = agent.answer("Give me a Java example", 5, history)
    assert code["answer"] and "```java" in code["answer"] and "extends" in code["answer"]
    assert any(code["answer"] in h["text"] for h in code["sources"])
    print("PECS verbatim code passed", flush=True)
    for query, markers in [
        ("What is JMM? What is PECS?", ["memory", "producer", "consumer"]),
        ("Redis vs Kafka", ["in-memory", "event streaming"]),
        ("JMM visibility", ["memory", "visib"]),
    ]:
        result = agent.answer(query, 5)
        assert result["sources"] and all(m in result["answer"].lower() for m in markers), query
        print(query, result["searches"], "searches passed", flush=True)


if __name__ == "__main__":
    check()
