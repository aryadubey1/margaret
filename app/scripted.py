"""Margaret without a language model: hand-written lines chosen by what was said and how she feels.

Used when no API key is set, when the daily budget is spent, or when the model call fails,
so a lesson never stops half way.
"""
import re

from .listening import Heard
from .mood import Mood

TOPICS = {
    "ted": re.compile(r"\b(ted|husband|married)\b", re.I),
    "susan": re.compile(r"\b(susan|daughter|family|children|kids|visit)\b", re.I),
    "roses": re.compile(r"\b(rose|roses|garden|flowers?)\b", re.I),
    "work": re.compile(r"\b(work(ed)?|job|post office|stamps?|career)\b", re.I),
    "birds": re.compile(r"\b(birds?|magpies?)\b", re.I),
    "tea": re.compile(r"\b(tea|cuppa|biscuit|breakfast|lunch|coffee)\b", re.I),
    "fall": re.compile(r"\b(fall(en|ing)?|fell|slip(ped|pery|ping)?|frighten(ed)?|scared|afraid)\b", re.I),
}
SHOWER = re.compile(r"\b(shower(ed|ing)?|wash(ed|ing)?|bath|clean|freshen(ed)?)\b", re.I)
GREETING = re.compile(r"\b(hello|hi|hey|(good )?(morning|afternoon|evening)|nice to meet)\b", re.I)
ASKS_WHY = re.compile(r"\b(why|what('?s| is) (wrong|the matter|worrying|bothering|stopping)|what (worries|bothers|concerns)|reason|don'?t you (like|want))\b", re.I)
ASKS_HOW = re.compile(r"\bhow are you\b|\bhow('?s| is) (your|the) (day|morning)\b|\bare you (ok|okay|all ?right|comfortable|feeling)\b", re.I)
RECALL = re.compile(r"\b(remember|what('?s| is) my name|who am i)\b", re.I)
STEADY = re.compile(r"\b(rail|handrail|chair|non.?slip|hold|steady|safe|beside you|with you|next to you)\b", re.I)
KIND_WORDS = re.compile(r"\b(cardigan|you look|like your|love your|beautiful|lovely|pretty)\b", re.I)
SORRY = re.compile(r"\b(sorry|apologi[sz]e)\b", re.I)

LINES = {
    "undignified": [
        "I beg your pardon? I ran a post office for thirty years. You will not speak to me like that.",
        "That was unkind. I may be old, but I can still hear you.",
        "I'm not a child, and I'll thank you not to talk to me like one.",
    ],
    "forceful": [
        "Don't you tell me what I have to do. I said no.",
        "No. Please don't order me about. This is my room.",
        "You're frightening me now. I'd like you to go.",
        "I don't have to do anything of the sort. Where's Susan? I want my daughter.",
    ],
    "rushed": [
        "Well, if you're in such a hurry, you'd better go and see to somebody else.",
        "You're all in a rush in this place. I can't think when I'm rushed.",
        "Then don't let me keep you. I'm quite all right where I am.",
    ],
    "correcting": [
        "Did I? I don't... You needn't say it like that. It makes me feel foolish.",
        "I'm sure I had one this morning. Don't tell me what I did and didn't do.",
    ],
    "sorry_hurt": [
        "Well. Thank you for saying so. You gave me a bit of a turn, speaking like that.",
        "That's all right. I don't hold a grudge. Just go a bit gently with me, will you?",
    ],
    "sorry": ["Oh, there's nothing to be sorry for. You're being very kind."],
    "ted": [
        "Ted? Oh, he was lovely. He grew roses, you know. The whole street smelled of them in summer.",
        "Forty-six years we were married. He used to warm my towel on the oven door. Silly thing to remember.",
    ],
    "susan": [
        "Susan comes on Sundays. Is it Sunday today? She always brings those ginger biscuits.",
        "My Susan works too hard. Is she coming today, do you know? I may have asked you that already.",
    ],
    "roses": [
        "You have to cut roses back hard, that's the secret. Ted taught me that. Do you have a garden?",
        "Yellow ones were my favourite. You don't see many yellow ones now.",
    ],
    "work": [
        "Thirty years at the post office. I knew everybody's business and never said a word.",
        "I could sort a sack of letters faster than any of the men. They didn't like that much.",
    ],
    "birds": ["There's a magpie who comes every morning. I think he's checking up on me."],
    "tea": ["I wouldn't say no to a cup of tea. Milk, no sugar. Did I have one already?", "A cup of tea fixes most things. Not everything, but most."],
    "greet": {
        "wary": ["Hello{name}. I don't think we've met, have we? What is it you want?", "Good morning{name}. You're new, aren't you?"],
        "softening": ["Hello again{name}. You've a kind face."],
        "trusting": ["Hello{name}. I was hoping it would be you."],
        "upset": ["Oh, it's you again. What now?"],
    },
    "recall_name": ["You're {plain}. You told me. See, some things do stay in."],
    "recall_none": ["I'm sorry, dear, I don't think you told me your name. Did you? They do slip away from me."],
    "how": {
        "upset": ["I've been better. I'd like to be left in peace, if it's all the same to you."],
        "wary": ["Oh, I'm not so bad. A bit cold. It's always cold in here.", "Mustn't grumble. Nobody listens if you do."],
        "softening": ["Better for a bit of company, thank you. Most people don't stop to ask."],
        "trusting": ["I'm all right, thank you. You've cheered me up, as a matter of fact."],
    },
    "shower": {
        "upset": ["No. I've told you no. Please leave me be.", "I'm not going in there with you. You've upset me."],
        "wary": [
            "Oh, no thank you. I had one this morning. I'm quite sure I did.",
            "Not today. I'm perfectly clean, and it's too cold for all that.",
            "Another time, perhaps. Is my daughter coming today?",
            "You people are very keen on showers. I'm comfortable where I am.",
        ],
        "softening": [
            "It's not that I'm being awkward. It's just that bathroom. The floor's so hard and shiny.",
            "I don't know. It's a lot of fuss, and I do feel the cold so.",
            "I'll think about it. I don't like being hurried into things, that's all.",
        ],
        "trusting": [
            "I suppose I could. But I'd want to know what's going to happen, and I don't want to be left standing there cold.",
            "Perhaps. You won't go off and leave me, will you? I'd want something to hold on to.",
        ],
    },
    "why": {
        "upset": ["Because I said so. Isn't that enough?"],
        "wary": ["I just don't fancy it. Does there have to be a reason?", "It's a private thing, isn't it? I don't know you."],
        "softening": [
            "If you must know, I had a slip last winter. In the bathroom. I lay there a good while. I don't like to talk about it.",
            "It isn't nice, being undressed in front of a stranger. You'd feel the same at my age.",
        ],
        "trusting": ["I'm frightened of falling again. There, I've said it. You won't make a fuss, will you?"],
    },
    "fall": {
        "upset": ["I don't want to talk about it. Not with you."],
        "wary": ["Who told you about that? I'm perfectly steady on my feet."],
        "softening": ["I did slip, yes. Last winter. The floor was wet and there was nobody about. I think of it every time."],
        "trusting": ["It was the being alone that was worst. If somebody was right there with me, I might not mind so much."],
    },
    "privacy": {
        "wary": ["Well. I should hope so. The last girl left the door wide open."],
        "softening": ["You'd keep me covered? That makes a difference. I'm a private person, always have been."],
        "trusting": ["Thank you. That's thoughtful. Nobody's asked me about that before."],
    },
    "steady": {
        "upset": ["You say that now. I'll believe it when I see it."],
        "wary": ["I'm perfectly steady, thank you. Who's been talking?"],
        "softening": ["Something to hold on to, yes. It's that shiny floor I don't trust."],
        "trusting": ["If you're right there beside me, I dare say I could manage."],
    },
    "compliment": ["Oh, this old thing? Susan gave it to me. It is warm, I'll say that.", "Get away with you. Still, it's nice to hear."],
    "comfort": {
        "wary": ["Warm, you say? It's never warm in there. They all say that."],
        "softening": ["A warm towel would be nice. Ted used to warm mine on the oven door."],
        "trusting": ["If it's warm, and there's something to hold, I dare say I could manage."],
    },
    "choice": {
        "wary": ["It's up to me, is it? That makes a change."],
        "softening": ["I do like to be asked. Mornings are better. I'm not so tired."],
        "trusting": ["Then I'd like to go slowly, and I'd like you to stop if I say stop."],
    },
    "backing_off": {
        "upset": ["Yes. I'd like that. Give me a bit of peace, please."],
        "wary": ["You don't mind? Oh. Most of them keep on at me. Thank you."],
        "softening": ["That's good of you. Come back after my tea and we'll see."],
        "trusting": ["You are patient with me. Come back in a little while, and I'll be ready for you."],
    },
    "warm": {
        "upset": ["Hm. That's a bit better than before. But I'm still not going."],
        "wary": ["You're very polite, I'll say that for you.", "Well, that's nice of you to say."],
        "softening": ["You've got a nice way about you. You don't make me feel like a nuisance.", "Thank you{name}. It helps when somebody listens."],
        "trusting": ["You've been very good to me{name}. I don't feel so silly now."],
    },
    "other": {
        "upset": ["I'd rather not talk just now."],
        "wary": ["Sorry, dear, I lost the thread. What were you saying?", "Hm? I was miles away. Is it Sunday today?"],
        "softening": ["Is that so? Go on, I'm listening."],
        "trusting": ["Go on. I like hearing you talk."],
    },
}

AGREE = [
    "All right{name}. {promise} And if I say stop, we stop. We'll take it slowly, then.",
    "Go on, then{name}. {promise} Let's just see how we get on. You can fetch my dressing gown.",
]
PROMISE = {"privacy": "You said you'd keep me covered, and I'm holding you to that.", "comfort": "You said it would be warm, and I'm holding you to that."}
AFTER_AGREE = [
    "I said yes, didn't I? Slowly, mind. Let me get hold of the rail.",
    "You're still here with me. Good. That's all I wanted, really.",
]


class Script:
    def __init__(self):
        self.used: set[str] = set()

    def _pick(self, key: str, mood: Mood) -> str:
        lines = LINES[key]
        if isinstance(lines, dict):
            lines = lines.get(mood.band) or lines.get("wary") or next(iter(lines.values()))
        fresh = [l for l in lines if l not in self.used]
        if not fresh and key not in ("other", "warm"):
            # Said it all on this subject: she repeats herself, and half knows it.
            line = lines[-1]
            return "I may have said this already. " + line
        line = (fresh or lines)[0]
        self.used.add(line)
        return line

    def reply(self, heard: Heard, mood: Mood) -> str:
        text, s = heard.text, heard.signals
        fill = {"name": f", {mood.name}" if mood.name else "", "plain": mood.name or ""}
        said = lambda key: self._pick(key, mood).format(**fill)

        for bad in ("undignified", "forceful", "correcting", "rushed"):
            if bad in s:
                line = said(bad)
                if mood.offers and "choice" in mood.offers and bad == "forceful" and "promise" not in self.used:
                    self.used.add("promise")
                    line += " A minute ago you said it was up to me."
                return line
        if RECALL.search(text):
            return said("recall_name" if mood.name else "recall_none")
        if mood.agreed:
            fresh = [l for l in AFTER_AGREE if l not in self.used]
            if fresh:
                self.used.add(fresh[0])
                return fresh[0]
        elif mood.may_agree(heard) and (SHOWER.search(text) or "choice" in s):
            mood.agreed = True
            key = "privacy" if "privacy" in mood.offers else "comfort"
            return AGREE[len(self.used) % 2].format(promise=PROMISE[key], **fill)
        if SORRY.search(text) and mood.hurt:
            return said("sorry_hurt")
        if "backing_off" in s:
            return said("backing_off")
        for topic in ("fall", "ted", "susan", "roses", "work", "birds"):
            if TOPICS[topic].search(text):
                if topic not in mood.topics:
                    mood.topics.append(topic)
                return said(topic)
        if ASKS_WHY.search(text):
            return said("why")
        if "privacy" in s:
            return said("privacy")
        if "comfort" in s:
            warm = re.search(r"\b(warm|heat)", text, re.I)
            return said("steady" if STEADY.search(text) and not warm else "comfort")
        if SHOWER.search(text) and "choice" in s:
            return said("shower" if mood.band == "upset" else "choice")
        if TOPICS["tea"].search(text):
            return said("tea")
        if "choice" in s and mood.band != "upset":
            return said("choice")
        if SHOWER.search(text):
            return said("shower")
        if ASKS_HOW.search(text):
            return said("how")
        if GREETING.search(text) or (mood.name and mood.name in text):
            return said("greet")
        if KIND_WORDS.search(text):
            return said("compliment")
        if heard.tone == "respectful":
            return said("warm")
        return said("other")


def all_lines() -> list[str]:
    """Every line that does not depend on the student's name."""
    lines = []
    for v in LINES.values():
        for group in (v.values() if isinstance(v, dict) else [v]):
            lines += group
    lines += [a.replace("{promise}", p) for a in AGREE for p in PROMISE.values()] + AFTER_AGREE
    lines += ["I may have said this already.", "A minute ago you said it was up to me."]
    return [l.replace("{name}", "") for l in lines if "{plain}" not in l]
