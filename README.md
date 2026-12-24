# A visit with Margaret

A voice role-play for aged-care students. The student is the care worker; Margaret is a fictional 82-year-old resident with mild memory loss who does not want a shower. The goal is not a yes. It is respect.

**Live:** https://margaret.aryadubey.tech (Chrome, Edge, Firefox or Safari, with a microphone; typing works too)

## What it does

| Brief | How |
|---|---|
| Voice in, voice out | The browser records, Whisper turns it into text, Kokoro speaks her reply. Both run on our own server. |
| Stays in character, remembers | Her trust, the student's name, promises made and topics covered are kept for the whole visit. She brings promises back up. |
| Rushed or forceful vs patient | Every turn is read for ten or so signals (an order, a rush, a choice, privacy...). They move her trust, and trust decides how she answers and whether she can say yes at all. |
| Student in distress | Checked first, on every turn, by plain rules that do not need a language model. The role-play pauses, a different voice speaks as the software, and the student is sent to a trainer. There is also an "I need a break" button. |
| Feedback | Communication, consent and dignity, each tied to the student's own words, plus a turn-by-turn view. |

## How a turn works

```
 microphone ─► Whisper ─► student OK? ──no──► pause, send to trainer
                              │ yes
                              ▼
                  read the tone ─► move her trust
                              │
                              ▼
              Claude writes her line, inside the limits trust sets
              (no key, over budget or an error: hand-written lines)
                              │
                              ▼
                      Kokoro speaks it
```

The model never decides how Margaret feels or whether she agrees. Code does. That keeps it fair between students, testable, and hard to talk round.

## Which brain is running

`GET /api/health` shows `"model": true` when a Claude key is set. Without one, Margaret uses her hand-written lines. **The live demo currently runs on the hand-written lines.** The Claude path is written and covered by tests with a stand-in model, but has not been run against the live API yet.

## Run it

```bash
python3 -m venv venv && venv/bin/pip install -r requirements.txt     # needs ffmpeg too
mkdir -p models && cd models
curl -LO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.int8.onnx
curl -LO https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin
cd .. && venv/bin/uvicorn app.main:app --port 8130
```

| Setting | Default | |
|---|---|---|
| `ANTHROPIC_API_KEY` | none | turns the language model on |
| `MARGARET_MODEL` | `claude-opus-5-6` | any current Claude model |
| `DAILY_CALLS` | 600 | after this many calls in a day she goes back to the hand-written lines |
| `WHISPER_MODEL` | `base.en` | `small.en` hears better and is slower |

Tests: `pip install -r requirements-dev.txt && python -m pytest`

## Where things are

`app/listening.py` tone and distress · `app/mood.py` trust and consent · `app/persona.py` who she is · `app/scripted.py` hand-written lines · `app/brain.py` Claude · `app/feedback.py` · `app/voice.py` · `static/` the page

## Privacy

Recordings are transcribed in memory and dropped. The conversation lives in memory and is deleted when the student gets their feedback, or after an hour. What a student says when distressed is never stored. No real student or resident data was used.

Built by Arya Dubey with an AI coding assistant (Claude Code). Speech: [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) and [faster-whisper](https://github.com/SYSTRAN/faster-whisper).
