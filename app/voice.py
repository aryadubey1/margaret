"""Speech in and out, both on this machine. No audio is sent to a third party or kept."""
import hashlib
import io
import os
import re
import subprocess
import threading
from collections import OrderedDict
from pathlib import Path

MODELS = os.getenv("MODELS_DIR", "models")
VOICE = os.getenv("MARGARET_VOICE", "bf_isabella")
_kokoro = _whisper = None
_speak_lock, _hear_lock = threading.Lock(), threading.Lock()
_cache: OrderedDict[str, bytes] = OrderedDict()


def load():
    global _kokoro, _whisper
    from faster_whisper import WhisperModel
    from kokoro_onnx import Kokoro
    _kokoro = Kokoro(f"{MODELS}/kokoro-v1.0.int8.onnx", f"{MODELS}/voices-v1.0.bin")
    _whisper = WhisperModel(os.getenv("WHISPER_MODEL", "base.en"), device="cpu", compute_type="int8", download_root=f"{MODELS}/whisper")


def prepare(texts: list[str]):
    """Render the lines we already know once and keep them on disk, so she answers without a pause.
    Only our own written lines are stored, never anything from a conversation."""
    for text in texts:
        for part in sentences(text):
            path = _path(part)
            if not path.exists():
                data = say(part)
                path.parent.mkdir(parents=True, exist_ok=True)
                tmp = path.with_suffix(".tmp")
                tmp.write_bytes(data)
                tmp.replace(path)


def _path(text: str, name: str = VOICE, speed: float = 0.84) -> Path:
    return Path(MODELS) / "lines" / (hashlib.sha1(f"{name}{speed}{text}".encode()).hexdigest() + ".mp3")


def ready() -> bool:
    return _kokoro is not None and _whisper is not None


def sentences(text: str) -> list[str]:
    """Short pieces, so the first words can play while the rest is still being made."""
    out: list[str] = []
    for part in re.findall(r"[^.!?]+[.!?]+|[^.!?]+$", text):
        part = part.strip()
        if part and out and len(out[-1]) < 18:
            out[-1] += " " + part
        elif part:
            out.append(part)
    return out


def say(text: str, voice: str = "margaret") -> bytes:
    import soundfile as sf
    name, speed = (VOICE, 0.84) if voice == "margaret" else ("bf_emma", 0.98)
    key = hashlib.sha1(f"{name}{speed}{text}".encode()).hexdigest()
    if key in _cache:
        _cache.move_to_end(key)
        return _cache[key]
    if (ready_made := _path(text, name, speed)).exists():
        return ready_made.read_bytes()
    with _speak_lock:
        audio, rate = _kokoro.create(text, voice=name, speed=speed, lang="en-gb")
    buf = io.BytesIO()
    sf.write(buf, audio, rate, format="MP3")
    _cache[key] = buf.getvalue()
    while len(_cache) > 400:
        _cache.popitem(last=False)
    return _cache[key]


def hear(blob: bytes) -> str:
    import numpy as np
    raw = subprocess.run(
        ["ffmpeg", "-nostdin", "-loglevel", "error", "-i", "pipe:0", "-t", "45", "-f", "f32le", "-ac", "1", "-ar", "16000", "pipe:1"],
        input=blob, capture_output=True, timeout=20,
    ).stdout
    if len(raw) < 16000:   # under a quarter of a second
        return ""
    with _hear_lock:
        segs, _ = _whisper.transcribe(np.frombuffer(raw, np.float32), beam_size=1, vad_filter=True, language="en",
                                      initial_prompt="A care worker talking with Margaret about having a shower.")
        return " ".join(s.text.strip() for s in segs).strip()
