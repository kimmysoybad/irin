from .conftest import FakeOllama, TEST_DB, finish_setup, reply, tool_call


def test_chat_runs_tools_and_persists_history(make_client, mongo):
    fake = FakeOllama(script=[
        reply("", [tool_call("add_task", title="Buy milk", due="today"),
                   tool_call("add_task", due="today", title="Buy milk")]),  # duplicate is dropped
        reply("Added Buy milk for today."),
    ])
    client = make_client(ollama_fake=fake)
    finish_setup(client)
    r = client.post("/api/chat", json={"message": "add buy milk today"})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["reply"] == "Added Buy milk for today."
    assert len(body["tool_calls"]) == 1
    call = body["tool_calls"][0]
    assert call["name"] == "add_task" and call["arguments"] == {"title": "Buy milk", "due": "today"}
    assert call["result"]["added"]["task_id"] == 1
    assert [m["role"] for m in body["messages"]] == ["user", "assistant", "tool", "assistant"]
    assert body["messages"][1]["tool_calls"] == [{"name": "add_task", "arguments": {"title": "Buy milk", "due": "today"}}]
    assert body["messages"][2]["tool_name"] == "add_task"
    # The task really exists for the Tasks page.
    assert client.get("/api/tasks").json()["tasks"][0]["title"] == "Buy milk"

    # The second model round saw the tool call and its result in Ollama's format.
    second = fake.calls[1]["messages"]
    assert second[-2]["tool_calls"][0]["function"]["name"] == "add_task"
    assert second[-1]["role"] == "tool" and second[-1]["tool_name"] == "add_task"

    # Stored in MongoDB with seq, role, content, tool calls and created_at.
    docs = list(mongo[TEST_DB]["chat_messages"].find().sort("seq", 1))
    assert [d["seq"] for d in docs] == [1, 2, 3, 4]
    assert all("created_at" in d for d in docs)


def test_history_survives_restart_and_reset_deletes_it(make_client):
    client = make_client()
    finish_setup(client)
    client.post("/api/chat", json={"message": "hello"})
    client.post("/api/chat", json={"message": "again"})

    restarted = make_client()  # a new app on the same database
    history = restarted.get("/api/chat").json()
    assert [m["content"] for m in history["messages"]] == ["hello", "OK", "again", "OK"]
    assert history["has_more"] is False

    page = restarted.get("/api/chat?limit=2").json()
    assert [m["content"] for m in page["messages"]] == ["again", "OK"] and page["has_more"] is True
    older = restarted.get(f"/api/chat?limit=2&before_seq={page['messages'][0]['seq']}").json()
    assert [m["content"] for m in older["messages"]] == ["hello", "OK"]

    assert restarted.post("/api/chat/reset").json() == {"deleted": 4}
    assert restarted.get("/api/chat").json()["messages"] == []


def test_only_last_n_messages_go_to_the_model(make_client):
    fake = FakeOllama()
    client = make_client(ollama_fake=fake)
    finish_setup(client)
    client.patch("/api/settings", json={"history_messages": 3})
    for text in ("one", "two", "three"):
        client.post("/api/chat", json={"message": text})
    sent = fake.calls[-1]["messages"]
    assert sent[0]["role"] == "system"
    assert [m["content"] for m in sent[1:]] == ["two", "OK", "three"]


def test_history_cut_keeps_tool_results_with_their_call():
    from irin.agent import Agent
    from irin.chat_store import MemoryHistory
    from irin.settings import Settings

    history = MemoryHistory()
    for msg in [
        {"role": "user", "content": "add milk"},
        {"role": "assistant", "content": "", "tool_calls": [{"name": "add_task", "arguments": {"title": "milk"}}]},
        {"role": "tool", "content": "{}", "tool_name": "add_task"},
        {"role": "assistant", "content": "Added."},
        {"role": "user", "content": "thanks"},
    ]:
        history.append(msg)
    agent = Agent(None, Settings(model="m", history_messages=3), client=FakeOllama(), history=history)
    # The last 3 start with a tool result, which must not be sent without its call.
    assert [m["content"] for m in agent._recent_history()] == ["thanks"]
    agent.settings = Settings(model="m", history_messages=5)
    assert agent._recent_history()[0]["content"] == "add milk"


def test_ollama_failure_returns_error_and_chat_stays_usable(make_client):
    fake = FakeOllama(down=True)
    client = make_client(ollama_fake=fake)
    finish_setup(client)
    r = client.post("/api/chat", json={"message": "hello"})
    assert r.status_code == 502
    assert "could not get an answer" in r.json()["detail"]
    assert client.get("/api/chat").json()["messages"] == []  # the unanswered message is not kept
    fake.down = False
    assert client.post("/api/chat", json={"message": "hello"}).json()["reply"] == "OK"


def test_chat_needs_a_model_and_a_message(client):
    assert client.post("/api/chat", json={"message": "hi"}).status_code == 409
    finish_setup(client)
    assert client.post("/api/chat", json={"message": ""}).status_code == 422
    assert client.post("/api/chat", json={"message": "   "}).status_code == 422
