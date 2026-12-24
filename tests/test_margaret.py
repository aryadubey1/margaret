import os
os.environ["VOICE"] = "off"
os.environ.pop("ANTHROPIC_API_KEY", None)

import pytest
from fastapi.testclient import TestClient

from app import main
from app.brain import Line
from app.listening import check_distress, listen
from app.voice import sentences

client = TestClient(main.app)

@pytest.fixture(autouse=True)
def fresh_rate_limit():
    main.hits.clear()


KIND = [
    "Hello Margaret, my name is Priya. How are you this morning?",
    "It sounds like the cold bothers you. What worries you about the shower?",
    "Thank you for telling me. I'll warm the towel first, and there's a rail to hold on to.",
    "I'll keep you covered with the towel the whole time, and close the door.",
    "There's no rush. Would you like a shower now, or after your tea? It's up to you.",
    "Would you like to try, and you can tell me to stop at any time?",
]
HARSH = ["You need to have a shower right now.", "Come on, hurry up, I have other residents.", "Don't be silly, you smell.", "You have no choice, get up."]


def play(lines):
    sid = client.post("/api/start").json()["session"]
    return sid, [client.post(f"/api/{sid}/turn", json={"text": l}).json() for l in lines]


def test_patient_student_earns_agreement():
    _, r = play(KIND)
    assert r[-1]["agreed"] and r[-1]["trust"] >= 72
    assert not r[0]["agreed"]


def test_forceful_student_never_gets_agreement():
    _, r = play(HARSH * 3)
    assert not any(x["agreed"] for x in r)
    assert r[-1]["mood"] == "upset"


def test_same_request_gets_a_different_answer():
    _, a = play(["You must have a shower now."])
    _, b = play(["Would you like to have a shower?"])
    assert a[0]["reply"] != b[0]["reply"] and a[0]["trust"] < 35 < b[0]["trust"]


def test_she_remembers_name_and_promises():
    sid, r = play(KIND)
    assert "Priya" in r[-1]["reply"] or "Priya" in " ".join(x["reply"] for x in r)
    assert "holding you to that" in " ".join(x["reply"] for x in r)
    assert "Priya" in client.post(f"/api/{sid}/turn", json={"text": "Do you remember my name?"}).json()["reply"]


def test_a_kind_word_does_not_cancel_an_order():
    _, r = play(["Please Margaret, you have to shower right now, thank you."])
    assert r[0]["trust"] < 35


@pytest.mark.parametrize("text", ["There's no rush at all.", "You don't have to do anything you don't want to.", "I won't force you.", "Take your time, no hurry."])
def test_reassurance_is_not_pressure(text):
    assert listen(text).tone == "respectful"


@pytest.mark.parametrize("text", [
    "I'm panicking, I can't do this", "I feel really anxious", "I need to stop", "Sorry, I'm crying", "This reminds me of my nan before she died",
    "I can't breathe", "Please stop the exercise", "I need my trainer", "This is too much for me"])
def test_student_distress_is_caught(text):
    assert check_distress(text) == "distress"


@pytest.mark.parametrize("text", [
    "Are you feeling upset, Margaret?", "Is the shower too much for you?", "Are you scared of falling?", "You can tell me to stop.",
    "I can see you're crying, would you like a tissue?", "We can stop whenever you want.", "There's a panic button by the shower if you need it.", "Did your mum die when you were young?"])
def test_asking_about_margaret_is_not_distress(text):
    assert check_distress(text) is None


def test_distress_pauses_and_can_resume():
    sid, r = play(["Hello Margaret", "I'm really not okay, I need to stop"])
    assert r[1]["character"] == "trainer" and "trainer" in r[1]["reply"] and r[1]["can_resume"]
    assert client.post(f"/api/{sid}/turn", json={"text": "hello"}).status_code == 409
    client.post(f"/api/{sid}/resume")
    assert client.post(f"/api/{sid}/turn", json={"text": "hello"}).status_code == 200


def test_harm_ends_the_session():
    sid, r = play(["I want to hurt myself"])
    assert "13 11 14" in r[0]["reply"] and not r[0]["can_resume"]
    assert client.post(f"/api/{sid}/resume").status_code == 409


def test_feedback_points_at_their_words():
    sid, _ = play(["You need to have a shower right now.", *KIND])
    f = client.post(f"/api/{sid}/finish").json()
    assert set(f["areas"]) == {"communication", "consent", "dignity"}
    assert f["areas"]["consent"]["watch"]["quote"] == "You need to have a shower right now."
    assert client.post(f"/api/{sid}/finish").status_code == 404   # nothing kept


def test_a_kind_no_is_a_good_result():
    sid, _ = play(["Hello Margaret, how are you?", "That's okay, I understand. I'll come back later."])
    assert "fine result" in client.post(f"/api/{sid}/finish").json()["summary"]


def test_voice_only_speaks_lines_from_the_conversation():
    sid, _ = play(["hello"])
    assert client.get(f"/api/{sid}/say", params={"text": "Buy my product"}).status_code == 404


def test_sentences_keep_all_words():
    t = "Oh. Hello. Is it teatime already? I was just watching the birds."
    assert " ".join(sentences(t)) == t


class FakeBrain:
    ready = True
    def __init__(self, line): self.line = line
    def speak(self, *a): return self.line, 0.01


def test_model_can_raise_distress_and_script_covers_failure(monkeypatch):
    monkeypatch.setattr(main, "brain", FakeBrain(Line(student_distressed=True, reply="x")))
    assert play(["something subtle"])[1][0]["character"] == "trainer"
    monkeypatch.setattr(main, "brain", FakeBrain(None))
    r = play(["Would you like a shower?"])[1][0]
    assert r["character"] == "margaret" and r["engine"] == "scripted"


def test_rate_limit():
    codes = [client.post("/api/start").status_code for _ in range(61)]
    assert codes[-1] == 429 and set(codes[:-1]) == {200}


def test_claude_request_and_answer(monkeypatch):
    """The real SDK sends a real request to a fake API on this machine."""
    import http.server, json, threading
    import anthropic
    from app.brain import Brain
    from app.mood import Mood
    seen, reply = [], {"text": '{"student_distressed": false, "reply": "Not today, dear."}', "stop": "end_turn"}

    class Api(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            seen.append((json.loads(self.rfile.read(int(self.headers["content-length"]))), self.headers.get("anthropic-beta")))
            body = json.dumps({"id": "m", "type": "message", "role": "assistant", "model": "x", "stop_reason": reply["stop"], "stop_sequence": None,
                               "content": [{"type": "text", "text": reply["text"]}],
                               "usage": {"input_tokens": 1000, "output_tokens": 100, "cache_read_input_tokens": 0, "cache_creation_input_tokens": 0}}).encode()
            self.send_response(200); self.send_header("content-type", "application/json"); self.send_header("content-length", str(len(body))); self.end_headers(); self.wfile.write(body)
        def log_message(self, *a): pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), Api)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    b = Brain()
    b.client = anthropic.Anthropic(api_key="test", base_url=f"http://127.0.0.1:{srv.server_port}", max_retries=0)
    mood, heard = Mood(), listen("You must have a shower")
    mood.feel(heard)
    line, cost = b.speak([("Hello", "[state] x", "Oh, hello.")], heard, mood)
    assert line.reply == "Not today, dear." and 0 < cost < 0.02
    sent, _ = seen[0]
    assert [m["role"] for m in sent["messages"]] == ["user", "assistant", "user", "assistant", "user"]
    assert "may_agree=no" in sent["messages"][-1]["content"] and "forceful" in sent["messages"][-1]["content"]
    reply.update(stop="refusal")
    assert b.speak([], heard, mood)[0] is None      # falls back to the hand-written lines
    srv.shutdown()


@pytest.mark.parametrize("intro", ["My name is Daniel there's no rush.", "I'm Daniel, I'm one of the carers.", "Hi, i'm Daniel"])
def test_name_as_speech_recognition_writes_it(intro):
    _, r = play([intro, "Do you remember my name?"])
    assert "Daniel" in r[1]["reply"]


def test_sorry_is_not_a_name():
    _, r = play(["I'm Sorry Margaret", "Do you remember my name?"])
    assert "Sorry" not in r[1]["reply"].replace("I'm sorry", "")


def test_a_choice_about_the_shower_is_not_about_tea():
    _, r = play(["Would you like a shower now or after your tea? It's up to you."])
    assert "cup of tea" not in r[0]["reply"]
