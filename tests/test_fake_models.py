from pydantic import BaseModel

from agentforge.llm.fake import FakeChatModel, HashEmbeddings


def test_scripted_replies_then_repeats_last():
    llm = FakeChatModel.scripted(["one", "two"])
    assert llm.invoke("a").content == "one"
    assert llm.invoke("b").content == "two"
    assert llm.invoke("c").content == "two"


def test_rules_pick_by_substring():
    llm = FakeChatModel.from_rules({"weather": "sunny"}, default="no idea")
    assert llm.invoke("what is the weather").content == "sunny"
    assert llm.invoke("something else").content == "no idea"


def test_structured_output_parses_json():
    class Answer(BaseModel):
        value: int

    llm = FakeChatModel.scripted(['sure, here: {"value": 7}'])
    out = llm.with_structured_output(Answer).invoke("anything")
    assert out.value == 7


def test_hash_embeddings_prefer_related_text():
    emb = HashEmbeddings()
    q = emb.embed_query("python web framework")
    near = emb.embed_query("a web framework written in python")
    far = emb.embed_query("banana bread recipe")
    dot = lambda a, b: sum(x * y for x, y in zip(a, b, strict=False))  # noqa: E731
    assert dot(q, near) > dot(q, far)
