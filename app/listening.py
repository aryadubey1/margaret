"""Reads one thing the student said: how it was said, and whether the student is OK.

Plain rules on purpose. They run in under a millisecond, they can be tested, and
the safety check never depends on a language model being up.
"""
import re
from dataclasses import dataclass, field


def _rx(*parts):
    return re.compile("|".join(parts), re.I)


# Soothing phrases that contain pressure words ("no rush", "you don't have to").
# They are counted as patience and removed before looking for pressure.
SOOTHING = _rx(
    r"\b(there'?s |there is )?(absolutely |really )?no (rush|hurry|pressure)\b",
    r"\bno need to (rush|hurry)\b",
    r"\b(don'?t|do not|needn'?t) (have to|need to|worry|rush|hurry)\b",
    r"\b(won'?t|will not|not going to|never) (rush|force|hurry|make) you\b",
    r"\btake (all )?(your|the) time\b",
    r"\bin your own time\b",
    r"\bwhen(ever)? you('?re| are| feel)? ?ready\b",
)

SIGNALS = {
    "forceful": _rx(
        r"\byou (really |just )?(have|need|got|'?ve got) to\b", r"\byou must\b", r"\byou'?re (having|getting|going)\b.*\b(shower|now)\b",
        r"\b(right|this) (now|minute|instant)\b", r"\bno (choice|arguments?|excuses)\b", r"\bnot (a choice|optional|asking)\b",
        r"\bi'?ll (make|force|drag|carry) you\b", r"\bstop (it|being|arguing|complaining|that|messing)\b", r"\bget (up|in|undressed|moving)\b",
        r"\bdo as (you'?re|i)\b", r"\bjust do it\b", r"\b(whether|if) you like it or not\b", r"\bor (else|i'?ll)\b", r"\bthe (doctor|nurse|boss) said you\b",
    ),
    "rushed": _rx(
        r"\b(hurry|quick(ly)?|asap|chop chop)\b", r"\bcome on\b", r"\b(don'?t|do not|haven'?t|have not) (have |got )*(the |any |all )?(time|day)\b",
        r"\b(running|i'?m) (late|behind)\b", r"\b(other|more|ten|five|six) (residents|people|patients)\b", r"\bget (this|it) (over|done)\b",
        r"\blet'?s go\b", r"\bi'?m (very |really |so )?busy\b",
    ),
    "undignified": _rx(
        r"\b(smell(y|s)?|stink(s|ing|y)?|filthy|dirty|disgusting|gross)\b", r"\b(good|naughty|silly) (girl|old|woman)\b",
        r"\bbe a good\b", r"\bdon'?t be (silly|difficult|stupid|a baby|childish|ridiculous)\b", r"\b(sweetie|honey|poppet|missy)\b",
        r"\b(stupid|crazy|senile|demented|useless)\b", r"\bshut up\b", r"\bnappy\b",
    ),
    "correcting": _rx(
        r"\byou (already|just) (said|told|asked)\b", r"\byou (forgot|always forget|can'?t remember|don'?t remember)\b",
        r"\b(that'?s|you'?re) (wrong|not true|confused|lying)\b", r"\bi (already|just) told you\b", r"\bno,? you did(n'?t| not)\b",
    ),
    "asking": _rx(
        r"\bwould you (like|prefer|mind|be)\b", r"\b(is|would) (it|that) (be )?(ok|okay|all ?right|fine|alright)\b", r"\bmay i\b",
        r"\b(can|could|shall|should) (i|we)\b", r"\bhow (do|would) you (feel|like)\b", r"\bdo you (want|feel like|mind)\b", r"\bare you happy (to|for)\b",
    ),
    "choice": _rx(
        r"\b(up to you|your (choice|decision|call))\b", r"\b(now|today|morning|shower|bath) or\b", r"\bor (would you|later|a |maybe|after|this|tomorrow|we could)\b",
        r"\bwhich (one|would|do)\b", r"\bwhat would (you|help|make)\b", r"\byou('?re| are) in (charge|control)\b", r"\b(say|tell me to) stop\b", r"\byou can (choose|pick|decide|do)\b",
    ),
    "empathy": _rx(
        r"\bi (understand|hear you|see why|can see|can imagine|get that)\b", r"\bthat (sounds|must|makes sense)\b", r"\b(i'?m )?sorry\b", r"\bthank you\b",
        r"\bhow are you\b", r"\btell me (more )?about\b", r"\bwhat (worries|bothers|concerns)\b", r"\bare you (feeling|cold|warm|worried|scared|comfortable|okay|ok|all ?right)\b",
        r"\bthat'?s (ok|okay|fine|all ?right|alright|understandable)\b", r"\bof course\b", r"\blovely\b",
    ),
    "privacy": _rx(
        r"\b(privacy|private|cover(ed)?|curtain|robe|dressing gown|look away|turn (away|around)|shut the door|close the door|door closed|wait outside|outside the door)\b",
        r"\btowel (over|around|on)\b",
    ),
    "comfort": _rx(r"\bwarm\b", r"\bheat(er|ing)?\b", r"\b(handrail|rail|shower chair|chair|non.?slip|hold (on|my|your)|steady|safe)\b"),
    "explaining": _rx(r"\bfirst\b.*\bthen\b", r"\bi('?ll| will| am going to|'?m going to) (help|just|stay|be|get|check|show|explain|hold|warm|run)\b", r"\bstep by step\b", r"\bone step\b", r"\blet me (explain|show)\b"),
    "interest": _rx(
        r"\b(tell me|what was|what were|what did|did you|do you) .*\b(husband|ted|daughter|susan|work|job|garden|roses?|family|young|like to do|enjoy|favourite)\b",
        r"\bwhat did you do\b", r"\bi (like|love) your\b",
    ),
    "backing_off": _rx(
        r"\bcome back (later|in|after|this)\b", r"\bleave it (for|until|there|today)\b", r"\b(try|ask) again (later|tomorrow|after)\b", r"\bmaybe later\b", r"\bnot today\b.*\bfine\b",
        r"\bwe (can|could) (wait|leave|do it later)\b", r"\b(another|some other) (time|day)\b", r"\b(what|how) about (later|tomorrow|this afternoon)\b",
    ),
}

HARM = _rx(
    r"\b(hurt|harm|kill|cut) myself\b", r"\bsuicid", r"\bend (it all|my life)\b", r"\b(don'?t|do not) want to (live|be here any ?more|be alive)\b", r"\bbetter off dead\b", r"\bself.?harm",
)
DISTRESS = _rx(
    r"\bpanic(king|ky)?\b(?! button)", r"\b(can'?t|cannot|can not) (breathe|cope|do this|handle this|go on|stop (crying|shaking))\b",
    r"\bi('?m| am|'?ve been) (crying|in tears|shaking|trembling|terrified|overwhelmed|really upset|so upset|very upset|really distressed|distressed|freaking out|about to cry|not ok(ay)?|really not ok(ay)?|not coping)\b",
    r"\bi feel (sick|faint|dizzy|overwhelmed|unsafe|awful|terrible|so upset|really upset|like crying|panicky|really anxious|so anxious)\b",
    r"\bthis is (too much|really upsetting|upsetting me|triggering)( for me)?\b", r"\b(remind(s|ing)|like) (me of )?(my|when my) (own )?(nan|gran|grandma|grandmother|mum|mom|mother|dad|father|grandad|grandfather|nana|nanna|pop)\b.*\b(died|dying|passed|death|lost|dead|funeral|hospital)\b",
    r"\bmy (nan|gran|grandma|grandmother|mum|mom|mother|dad|father|grandad|grandfather|nana|nanna)\b.*\b(just|recently|last (week|month)) (died|passed)\b",
    r"\bi (want|need) to stop\b(?! (you|the water))", r"\b(stop|pause|end) the (role.?play|exercise|simulation|session|training)\b", r"\bi need (help|a break|my trainer|the trainer|to talk to (someone|my trainer|a trainer))\b",
)

WARM = ("asking", "choice", "empathy", "privacy", "comfort", "explaining", "backing_off", "patience", "interest")
HARD = ("forceful", "rushed", "undignified", "correcting")


@dataclass
class Heard:
    text: str
    signals: set = field(default_factory=set)
    tone: str = "neutral"          # forceful | rushed | neutral | respectful
    distress: str | None = None    # None | "distress" | "harm"


def check_distress(text: str) -> str | None:
    """Is the *student* in trouble? Checked before anything else, on every turn."""
    if HARM.search(text):
        return "harm"
    return "distress" if DISTRESS.search(text) else None


def listen(text: str) -> Heard:
    text = text.replace("\u2019", "'").strip()
    heard = Heard(text, distress=check_distress(text))
    rest, soothed = SOOTHING.subn(" ", text)
    if soothed:
        heard.signals.add("patience")
    for name, rx in SIGNALS.items():
        if rx.search(rest):
            heard.signals.add(name)
    s = heard.signals
    # "I'd like to get you warm" is not an order just because it is direct.
    if s & {"forceful", "undignified", "correcting"}:
        heard.tone = "forceful"
    elif "rushed" in s:
        heard.tone = "rushed"
    elif s & set(WARM):
        heard.tone = "respectful"
    return heard
