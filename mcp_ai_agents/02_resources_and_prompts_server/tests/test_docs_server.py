import pytest
from docs_server import DEFAULT_DIR, DocLibrary, build_server


def make_library(tmp_path):
    (tmp_path / "alpha.md").write_text("# Alpha\nthe first doc\nmentions Paris", encoding="utf-8")
    (tmp_path / "beta.md").write_text("# Beta\nsecond doc", encoding="utf-8")
    return DocLibrary(tmp_path)


def test_library_lists_and_searches(tmp_path):
    lib = make_library(tmp_path)
    assert lib.names() == ["alpha", "beta"]
    assert lib.search("paris") == [{"doc": "alpha", "line": "mentions Paris"}]


@pytest.mark.parametrize("bad", ["../secret", "..", "nope", "/etc/passwd"])
def test_library_refuses_unknown_or_escaping_names(tmp_path, bad):
    with pytest.raises(FileNotFoundError):
        make_library(tmp_path).read(bad)


async def test_resources_and_templates_are_registered(tmp_path):
    mcp = build_server(make_library(tmp_path))
    assert [str(r.uri) for r in await mcp.list_resources()] == ["docs://index"]
    assert [t.uriTemplate for t in await mcp.list_resource_templates()] == ["docs://{name}"]
    content = list(await mcp.read_resource("docs://alpha"))[0].content
    assert "the first doc" in content


async def test_prompts_render_with_doc_text(tmp_path):
    mcp = build_server(make_library(tmp_path))
    assert {p.name for p in await mcp.list_prompts()} == {"summarize_doc", "compare_docs"}
    result = await mcp.get_prompt("summarize_doc", {"name": "beta", "style": "a haiku"})
    assert "a haiku" in result.messages[0].content.text and "second doc" in result.messages[0].content.text


def test_bundled_sample_docs_are_visible():
    assert "company_handbook" in DocLibrary(DEFAULT_DIR).names()
