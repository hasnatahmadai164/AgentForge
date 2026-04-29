import json

from fastapi.testclient import TestClient
from meeting_notes import MeetingNotesAgent, Notes, speakers_in, split_transcript
from meeting_notes_api import app, get_agent

from agentforge.llm.fake import FakeChatModel
from agentforge.tools.comms import send_email_tool

TRANSCRIPT = """Dana: Let's start with the launch. Are we ready?
Omar: Almost. The docs still need a pass.
Dana: Okay, Omar will finish the docs by Friday. We decided to ship on Monday.
Lee: I can run the final load test tomorrow.
"""


def notes_json(**kw):
    base = {
        "summary": "The team prepared the launch.",
        "decisions": ["Ship on Monday"],
        "action_items": [
            {"owner": "Omar", "task": "Finish the docs", "due": "Friday"},
            {"owner": "Lee", "task": "Run the load test", "due": "tomorrow"},
        ],
        "open_questions": [],
    }
    base.update(kw)
    return json.dumps(base)


def test_speakers_are_found_from_turn_labels():
    assert speakers_in(TRANSCRIPT) == ["Dana", "Lee", "Omar"]
    assert speakers_in("Ana Ruiz: hi\nthis line: is not a speaker line") == ["Ana Ruiz"]


def test_split_keeps_turns_whole_and_respects_the_limit():
    parts = split_transcript(TRANSCRIPT, max_chars=100)
    assert len(parts) > 1 and "".join(parts) == TRANSCRIPT
    assert all(len(p) <= 100 for p in parts)
    assert all(p.rstrip("\n").split("\n")[0].split(":")[0] in {"Dana", "Omar", "Lee"} for p in parts)


def test_a_huge_single_line_is_still_cut():
    parts = split_transcript("x" * 250, max_chars=100)
    assert [len(p) for p in parts] == [100, 100, 50]


def test_single_chunk_notes():
    llm = FakeChatModel.scripted([notes_json()])
    result = MeetingNotesAgent(llm).summarize(TRANSCRIPT)
    assert result.parts == 1 and result.notes.decisions == ["Ship on Monday"]
    assert [(a.owner, a.due) for a in result.notes.action_items] == [("Omar", "Friday"), ("Lee", "tomorrow")]
    assert result.reassigned == []


def test_unknown_owner_becomes_unassigned():
    llm = FakeChatModel.scripted([notes_json(action_items=[{"owner": "Priya", "task": "Call the vendor", "due": ""}])])
    result = MeetingNotesAgent(llm).summarize(TRANSCRIPT)
    assert result.notes.action_items[0].owner == "unassigned" and result.reassigned == ["Priya"]


def test_long_transcripts_are_merged_without_duplicates():
    first = notes_json(summary="Part one.", decisions=["Ship on Monday"])
    second = notes_json(summary="Part two.", decisions=["ship  on monday", "Hire a tester"])
    llm = FakeChatModel.scripted([first, second, "The team prepared and agreed to launch."])
    result = MeetingNotesAgent(llm, chunk_chars=150).summarize(TRANSCRIPT)
    assert result.parts == 2
    assert result.notes.summary == "The team prepared and agreed to launch."
    assert result.notes.decisions == ["Ship on Monday", "Hire a tester"]
    assert len(result.notes.action_items) == 2  # same two tasks in both parts


def test_bad_json_is_repaired():
    llm = FakeChatModel.scripted(["Here are your notes!", notes_json()])
    assert MeetingNotesAgent(llm).summarize(TRANSCRIPT).notes.summary


def test_email_body_and_dry_run_send():
    notes = Notes.model_validate_json(notes_json(open_questions=["Who owns support?"]))
    agent = MeetingNotesAgent(FakeChatModel.scripted(["x"]), email_tool=send_email_tool("me@example.com", dry_run=True))
    body = agent.email_body(notes)
    assert "- Omar: Finish the docs (due Friday)" in body and "Open questions:" in body
    assert agent.send_summary(notes, "team@example.com").startswith("dry run, nothing sent")
    assert MeetingNotesAgent(FakeChatModel.scripted(["x"])).send_summary(notes, "a@b.co") == "no email tool configured"


def test_api():
    agent = MeetingNotesAgent(FakeChatModel.scripted([notes_json()]), email_tool=send_email_tool("me@example.com"))
    app.dependency_overrides[get_agent] = lambda: agent
    client = TestClient(app)
    body = client.post("/meetings/summarize", json={"transcript": TRANSCRIPT, "email_to": "team@example.com"}).json()
    assert body["speakers"] == ["Dana", "Lee", "Omar"] and body["email"].startswith("dry run")
    assert client.post("/meetings/summarize", json={"transcript": TRANSCRIPT, "email_to": "nope"}).status_code == 422
    app.dependency_overrides.clear()
