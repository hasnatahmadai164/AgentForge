import pytest
from fastapi.testclient import TestClient
from pdf_chat import PdfChat, PdfError
from pdf_chat_api import app, get_chat

from agentforge.llm.fake import FakeChatModel, HashEmbeddings


def make_pdf(pages: list[str]) -> bytes:
    """tiny hand written pdf, one line of helvetica text per page"""
    objs: list[bytes] = []
    n = len(pages)
    kids = " ".join(f"{3 + i * 2} 0 R" for i in range(n))
    objs.append(b"<< /Type /Catalog /Pages 2 0 R >>")
    objs.append(f"<< /Type /Pages /Kids [{kids}] /Count {n} >>".encode())
    font_id = 3 + n * 2
    for i, text in enumerate(pages):
        content_id = 4 + i * 2
        objs.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {content_id} 0 R "
            f"/Resources << /Font << /F1 {font_id} 0 R >> >> >>".encode()
        )
        stream = f"BT /F1 12 Tf 72 700 Td ({text}) Tj ET".encode()
        objs.append(b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream")
    objs.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for i, body in enumerate(objs, start=1):
        offsets.append(len(out))
        out += f"{i} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode()
    for off in offsets:
        out += f"{off:010d} 00000 n \n".encode()
    out += f"trailer\n<< /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF".encode()
    return bytes(out)


PAGES = ["Penguins live in the southern hemisphere", "Camels store fat in their humps for energy"]


def chat(reply="Camels store fat [1]."):
    return PdfChat(FakeChatModel.scripted([reply]), HashEmbeddings())


def test_page_numbers_survive_into_sources():
    c = chat()
    rec = c.add_pdf("animals.pdf", make_pdf(PAGES))
    assert rec.pages == 2
    out = c.ask("what do camels store in their humps?", k=1)
    assert out.sources[0].page == 2 and out.sources[0].source == "animals.pdf"


def test_restricting_to_one_document():
    c = chat()
    first = c.add_pdf("a.pdf", make_pdf(["Alpha paper about volcanoes and lava"]))
    c.add_pdf("b.pdf", make_pdf(["Beta paper about glaciers and ice"]))
    out = c.ask("tell me about volcanoes", doc_id=first.doc_id, k=3)
    assert {s.source for s in out.sources} == {"a.pdf"}


def test_remove_drops_chunks():
    c = chat()
    rec = c.add_pdf("a.pdf", make_pdf(PAGES))
    c.remove(rec.doc_id)
    assert c.ask("camels").text.startswith("I could not find")
    with pytest.raises(PdfError):
        c.remove(rec.doc_id)


@pytest.mark.parametrize("data", [b"hello", b"%PDF-1.4 broken", b""])
def test_bad_files_are_rejected(data):
    with pytest.raises(PdfError):
        chat().add_pdf("x.pdf", data)


def test_size_limit():
    c = chat()
    c.max_bytes = 10
    with pytest.raises(PdfError, match="large"):
        c.add_pdf("x.pdf", make_pdf(PAGES))


def test_api_flow():
    c = chat("Penguins live in the south [1].")
    app.dependency_overrides[get_chat] = lambda: c
    client = TestClient(app)
    up = client.post("/pdf/upload", files={"file": ("p.pdf", make_pdf(PAGES), "application/pdf")})
    assert up.status_code == 200
    doc_id = up.json()["doc_id"]
    body = client.post("/pdf/ask", json={"question": "where do penguins live?", "doc_id": doc_id}).json()
    assert body["sources"][0]["page"] == 1
    assert client.post("/pdf/upload", files={"file": ("x.txt", b"nope", "text/plain")}).status_code == 422
    assert client.post("/pdf/ask", json={"question": "anything here?", "doc_id": "nope"}).status_code == 404
    assert client.delete(f"/pdf/files/{doc_id}").status_code == 204
    assert client.get("/pdf/files").json() == []
    app.dependency_overrides.clear()
