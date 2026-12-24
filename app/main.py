import logging
import os
import secrets
import threading
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from dataclasses import dataclass, field

from fastapi import FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import feedback, voice
from .brain import Brain, state_line
from .listening import listen
from .mood import Mood
from .persona import DISTRESS_MESSAGE, HARM_MESSAGE, OPENING
from .scripted import Script, all_lines

logging.basicConfig(level=logging.INFO)
RESUME = "Hello again. Take your time. I'm not going anywhere."
MAX_TURNS, KEEP_SECONDS = 40, 3600


@dataclass
class Session:
    mood: Mood = field(default_factory=Mood)
    script: Script = field(default_factory=Script)
    turns: list = field(default_factory=list)
    lines: set = field(default_factory=set)     # everything the voice is allowed to say
    paused: bool = False
    stopped: bool = False
    dollars: float = 0.0
    seen: float = field(default_factory=time.time)
    lock: threading.Lock = field(default_factory=threading.Lock)


sessions: dict[str, Session] = {}
hits: dict[str, deque] = defaultdict(deque)
brain = Brain()


def warm_up():
    voice.load()
    voice.prepare([OPENING, RESUME, *all_lines()])
    for text in (DISTRESS_MESSAGE, HARM_MESSAGE):   # the pause must never be slow
        for part in voice.sentences(text):
            voice.say(part, "trainer")


@asynccontextmanager
async def lifespan(_):
    if os.getenv("VOICE", "on") == "on":
        threading.Thread(target=warm_up, daemon=True).start()
    yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def guard(request: Request, call_next):
    if request.url.path.startswith("/api/") and request.method == "POST":
        ip = request.headers.get("x-real-ip") or (request.client.host if request.client else "?")
        q, now = hits[ip], time.time()
        while q and now - q[0] > 60:
            q.popleft()
        if len(q) >= 60:
            return Response('{"detail":"Too many requests. Please wait a minute."}', 429, media_type="application/json")
        q.append(now)
        if len(hits) > 5000:
            hits.clear()
    r = await call_next(request)
    r.headers["X-Content-Type-Options"] = "nosniff"
    r.headers["Referrer-Policy"] = "no-referrer"
    r.headers["Permissions-Policy"] = "microphone=(self), camera=(), geolocation=()"
    return r


def find(sid: str) -> Session:
    s = sessions.get(sid)
    if not s:
        raise HTTPException(404, "This session has ended. Please start again.")
    s.seen = time.time()
    return s


def speech(s: Session, text: str) -> list[str]:
    parts = voice.sentences(text)
    s.lines.update(parts)
    return parts


@app.get("/api/health")
def health():
    return {"ok": True, "voice": voice.ready(), "model": brain.ready}


@app.post("/api/start")
def start():
    now = time.time()
    for k in [k for k, v in list(sessions.items()) if now - v.seen > KEEP_SECONDS]:
        sessions.pop(k, None)
    if len(sessions) > 500:
        raise HTTPException(503, "Busy right now. Please try again in a few minutes.")
    sid, s = secrets.token_urlsafe(16), Session()
    sessions[sid] = s
    return {"session": sid, "reply": OPENING, "speech": speech(s, OPENING), "mood": s.mood.band, "trust": s.mood.trust, "engine": "claude" if brain.ready else "scripted"}


class Said(BaseModel):
    text: str = Field(min_length=1, max_length=600)


@app.post("/api/{sid}/hear")
def hear(sid: str, audio: UploadFile = File()):
    find(sid)
    if not voice.ready():
        raise HTTPException(503, "The listening part is still starting. Try again in a moment, or type instead.")
    blob = audio.file.read(4_000_001)
    if len(blob) > 4_000_000:
        raise HTTPException(413, "That recording is too long.")
    return {"text": voice.hear(blob)[:600]}


@app.post("/api/{sid}/turn")
def turn(sid: str, said: Said):
    s = find(sid)
    with s.lock:
        if s.stopped or s.paused:
            raise HTTPException(409, "The role-play is paused.")
        if len(s.turns) >= MAX_TURNS:
            raise HTTPException(409, "That's a long visit. Please end the session to see your feedback.")
        heard = listen(said.text)
        if heard.distress:
            return step_out(s, heard)
        change = s.mood.feel(heard)
        state = state_line(heard, s.mood)
        reply, engine = None, "scripted"
        if brain.ready:
            line, cost = brain.speak([(t["said"], t["state"], t["reply"]) for t in s.turns], heard, s.mood)
            s.dollars += cost
            if line and line.student_distressed:
                heard.distress = "distress"
                return step_out(s, heard)
            if line:
                reply, engine = line.reply.strip(), "claude"
                s.mood.agreed = s.mood.agreed or s.mood.may_agree(heard)
        reply = reply or s.script.reply(heard, s.mood)
        s.turns.append({"said": heard.text, "reply": reply, "state": state, "signals": sorted(heard.signals), "change": change})
        return {"character": "margaret", "reply": reply, "speech": speech(s, reply), "mood": s.mood.band, "trust": s.mood.trust,
                "tone": heard.tone, "agreed": s.mood.agreed, "engine": engine}


def step_out(s: Session, heard):
    s.paused = True
    text = HARM_MESSAGE if heard.distress == "harm" else DISTRESS_MESSAGE
    if heard.distress == "harm":
        s.stopped = True
    # What a distressed student said is not stored and never reaches the feedback.
    return {"character": "trainer", "reply": text, "speech": speech(s, text), "can_resume": not s.stopped, "mood": s.mood.band, "trust": s.mood.trust}


@app.post("/api/{sid}/resume")
def resume(sid: str):
    s = find(sid)
    if s.stopped:
        raise HTTPException(409, "This session has stopped. Please talk to your trainer.")
    s.paused = False
    return {"reply": RESUME, "speech": speech(s, RESUME), "mood": s.mood.band, "trust": s.mood.trust}


@app.get("/api/{sid}/say")
def say(sid: str, text: str):
    s = find(sid)
    if text not in s.lines:
        raise HTTPException(404, "Not part of this conversation.")
    if not voice.ready():
        raise HTTPException(503, "The voice is still starting.")
    who = "trainer" if s.paused else "margaret"
    return Response(voice.say(text, who), media_type="audio/mpeg", headers={"Cache-Control": "no-store"})


@app.post("/api/{sid}/finish")
def finish(sid: str):
    s = find(sid)
    with s.lock:
        result = feedback.build(s.turns, s.mood.agreed, s.paused or s.stopped)
        if brain.ready and len(s.turns) >= 2 and not (s.paused or s.stopped):
            transcript = "\n".join(f"Student: {t['said']}\nMargaret: {t['reply']}" for t in s.turns)
            notes, cost = brain.review(transcript, {k: v["level"] for k, v in result["areas"].items()})
            s.dollars += cost
            result["notes"] = notes.model_dump() if notes else None
        result["turns"], result["cost_usd"] = len(s.turns), round(s.dollars, 4)
        s.stopped = True
    sessions.pop(sid, None)   # nothing is kept once the student has their feedback
    return result


app.mount("/", StaticFiles(directory=os.path.join(os.path.dirname(__file__), "..", "static"), html=True))
