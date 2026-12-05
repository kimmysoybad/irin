from ollama import Message

from irin.agent import clean_reply, unique_tool_calls


def _call(name, **args):
    return Message.ToolCall(function=Message.ToolCall.Function(name=name, arguments=args))


def test_clean_reply_removes_reasoning():
    assert clean_reply("<think>long reasoning</think>\n\nTask added!") == "Task added!"
    # Opening tag was in the prompt template, so only the closing tag appears.
    assert clean_reply("Okay, the user wants...\n</think>\n\nDone.") == "Done."
    assert clean_reply("Plain answer.") == "Plain answer."
    assert clean_reply(None) == ""


def test_unique_tool_calls_drops_exact_duplicates():
    calls = [
        _call("add_task", title="Report", due="tomorrow"),
        _call("add_task", due="tomorrow", title="Report"),  # same call, different key order
        _call("add_task", title="Milk"),
    ]
    unique = unique_tool_calls(calls)
    assert [c.function.arguments["title"] for c in unique] == ["Report", "Milk"]
    assert unique_tool_calls(None) == []
