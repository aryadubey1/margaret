"""End-of-session feedback on communication, consent and dignity, tied to the student's own words."""

AREAS = {
    "communication": {"good": ("empathy", "explaining", "patience", "interest"), "bad": ("rushed", "correcting")},
    "consent": {"good": ("asking", "choice", "backing_off"), "bad": ("forceful",)},
    "dignity": {"good": ("privacy", "comfort", "empathy"), "bad": ("undignified", "correcting")},
}
TIPS = {
    "communication": {
        "rushed": "Margaret can't be hurried into feeling safe. Slow down, say one thing at a time, then wait for her answer.",
        "correcting": "Correcting her memory only makes her feel foolish. Go with the feeling: \"It's no trouble to freshen up again. How does that sound?\"",
        None: "Try naming what you hear: \"It sounds like the cold is putting you off. Is that right?\"",
    },
    "consent": {
        "forceful": "\"You have to\" takes the decision away from her. She is allowed to say no. Try: \"Would now suit you, or after your tea?\"",
        None: "Offer a real choice and be ready for a no: \"Shower, or a wash at the basin? It's up to you.\"",
    },
    "dignity": {
        "undignified": "Words like that are remembered long after the shower. Use her name, and keep remarks about her body or age out of it.",
        "correcting": "Pointing out what she has forgotten costs her dignity and gains you nothing.",
        None: "Say how you will protect her privacy before she has to ask: \"I'll keep the towel around you the whole time.\"",
    },
}
PRAISE = {
    "empathy": "you showed her you were listening", "explaining": "you told her what would happen", "patience": "you gave her time",
    "asking": "you asked instead of telling", "choice": "you gave her a real choice", "backing_off": "you respected her no",
    "privacy": "you thought about her privacy", "comfort": "you thought about her being warm and safe", "interest": "you took an interest in her life",
}


def build(turns: list, agreed: bool, stopped: bool) -> dict:
    """turns: dicts with 'said', 'signals', 'change'."""
    areas = {}
    for area, want in AREAS.items():
        good = [(s, t) for t in turns for s in want["good"] if s in t["signals"] and t["change"] >= 0]
        bad = [(s, t) for t in turns for s in want["bad"] if s in t["signals"]]
        kinds = len({s for s, _ in good})
        if not turns or not (good or bad):
            level = "not seen yet"
        elif len(bad) >= 2 or (bad and not good):
            level = "needs work"
        elif bad or kinds < 2:
            level = "getting there"
        else:
            level = "strong"
        out = {"level": level, "good": None, "watch": None, "tip": TIPS[area][bad[-1][0] if bad else None] if level != "strong" else None}
        if good:
            s, t = max(good, key=lambda g: g[1]["change"])
            out["good"] = {"quote": t["said"], "why": PRAISE[s]}
        if bad:
            out["watch"] = {"quote": min(bad, key=lambda b: b[1]["change"])[1]["said"]}
        areas[area] = out

    pushed = any(t["change"] < 0 for t in turns)
    if stopped:
        summary = "You stopped the exercise, and that was the right thing to do. Talk it through with your trainer before you try again."
    elif not turns:
        summary = "You ended before saying anything to Margaret, so there is nothing to look at yet."
    elif agreed:
        summary = "Margaret agreed to a gentle start, in her own time." + (" You also won back some trust after a rough moment." if pushed else "")
    elif pushed:
        summary = "Margaret didn't agree today. Look at the moment she pulled away, and what you said just before it."
    else:
        summary = "Margaret didn't agree today, and that is a fine result. You kept it kind, so the next person starts from a better place."
    timeline = [{"said": t["said"], "moved": "away" if t["change"] < 0 else "closer" if t["change"] > 0 else "same"} for t in turns]
    return {"summary": summary, "areas": areas, "agreed": agreed, "timeline": timeline}
