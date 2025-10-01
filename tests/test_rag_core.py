from langchain_core.documents import Document

from agentforge.llm.fake import FakeChatModel, HashEmbeddings
from agentforge.rag.citations import cited_documents, format_context
from agentforge.rag.rerank import lexical_rerank, llm_rerank
from agentforge.rag.retrievers import BM25Retriever, HybridRetriever, reciprocal_rank_fusion
from agentforge.rag.splitters import split_documents
from agentforge.rag.stores import build_vector_store

DOCS = [
    Document(
        page_content="Python is a programming language used for data science and web apps.", metadata={"source": "py"}
    ),
    Document(page_content="The Eiffel Tower is in Paris and was finished in 1889.", metadata={"source": "paris"}),
    Document(page_content="Bananas are rich in potassium and grow in tropical places.", metadata={"source": "fruit"}),
]


def test_split_adds_stable_ids():
    long = Document(page_content="sentence. " * 300, metadata={"source": "x"})
    chunks = split_documents([long], chunk_size=200, overlap=20)
    assert len(chunks) > 3
    assert len({c.metadata["chunk_id"] for c in chunks}) == len(chunks)


def test_vector_store_similarity():
    store = build_vector_store(split_documents(DOCS), HashEmbeddings())
    hit = store.similarity_search("where is the eiffel tower", k=1)[0]
    assert hit.metadata["source"] == "paris"


def test_bm25_ranks_keyword_match_first():
    bm25 = BM25Retriever(docs=split_documents(DOCS), k=2)
    out = bm25.invoke("potassium bananas")
    assert out[0].metadata["source"] == "fruit"


def test_rrf_prefers_docs_in_both_lists():
    a, b, c = DOCS
    fused = reciprocal_rank_fusion([[a, b], [c, b]])
    assert fused[0] is b


def test_hybrid_retriever_combines_sources():
    chunks = split_documents(DOCS)
    store = build_vector_store(chunks, HashEmbeddings())
    hybrid = HybridRetriever(
        retrievers=[store.as_retriever(search_kwargs={"k": 2}), BM25Retriever(docs=chunks, k=2)], k=2
    )
    sources = [d.metadata["source"] for d in hybrid.invoke("python programming")]
    assert sources[0] == "py"


def test_lexical_rerank_orders_by_overlap():
    out = lexical_rerank("tower in paris", DOCS, top_n=2)
    assert out[0].metadata["source"] == "paris"


def test_llm_rerank_uses_scores_and_survives_junk():
    llm = FakeChatModel.scripted(['{"scores": [1, 2, 9]}'])
    assert llm_rerank(llm, "q", DOCS, top_n=1)[0].metadata["source"] == "fruit"
    junk = FakeChatModel.scripted(["no idea"])
    assert llm_rerank(junk, "q", DOCS, top_n=2) == DOCS[:2]


def test_citations_roundtrip():
    ctx = format_context(DOCS)
    assert ctx.startswith("[1] (py)")
    assert cited_documents("It is in Paris [2].", DOCS) == [DOCS[1]]


def test_generate_answer_cites_only_used_docs():
    from agentforge.rag.answer import NO_CONTEXT, generate_answer

    llm = FakeChatModel.scripted(["It is in Paris [2]."])
    out = generate_answer(llm, "where?", DOCS)
    assert [s.source for s in out.sources] == ["paris"]
    empty = generate_answer(llm, "where?", [])
    assert empty.text == NO_CONTEXT and len(llm.calls) == 1


def test_bm25_finds_matches_in_a_tiny_corpus():
    from agentforge.rag.retrievers import BM25Retriever

    docs = [Document(page_content="Camels store fat in humps."), Document(page_content="Penguins swim fast.")]
    hits = BM25Retriever(docs=docs).invoke("camels humps")
    assert [d.page_content for d in hits] == ["Camels store fat in humps."]
    assert BM25Retriever(docs=docs).invoke("zebra") == []
