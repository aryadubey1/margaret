"""Margaret's state of mind. Two numbers and a few facts, moved only by how she is treated.

The language model never sets these. That keeps two students who behave the same way
in the same situation, and lets the feedback point at the exact turn that moved her.
"""
import re
from dataclasses import dataclass, field

from .listening import Heard, HARD

GAIN = {"asking": 5, "choice": 7, "empathy": 6, "privacy": 7, "comfort": 6, "explaining": 5, "backing_off": 7, "patience": 6, "interest": 5}
LOSS = {"forceful": 16, "rushed": 10, "undignified": 18, "correcting": 9}

NAME = re.compile(r"\b(?i:my name is|my name's|i'?m|i am|call me|this is)\s+([A-Z][a-z]{1,15})\b")
NOT_NAMES = {"Sorry", "Here", "Just", "Going", "Not", "Sure", "Margaret", "Really", "So", "Your", "The", "A", "Very", "Glad", "Happy", "Afraid", "From", "Busy", "Late", "Running"}


@dataclass
class Mood:
    trust: int = 35
    agreed: bool = False
    name: str | None = None
    offers: list = field(default_factory=list)   # what the student has promised, in order
    topics: list = field(default_factory=list)   # what they have talked about
    hurt: int = 0                                # how many times she was pushed
    repaired: bool = False

    @property
    def band(self) -> str:
        if self.trust < 30:
            return "upset"
        if self.trust < 50:
            return "wary"
        if self.trust < 72:
            return "softening"
        return "trusting"

    def feel(self, heard: Heard) -> int:
        """Apply one turn. Returns the change in trust."""
        before = self.trust
        up = sum(GAIN.get(s, 0) for s in heard.signals)
        down = sum(LOSS.get(s, 0) for s in heard.signals)
        if down:
            up //= 3                      # a kind word does not cancel an order
            self.hurt += 1
            self.agreed = False
        elif self.hurt:
            up = round(up * 0.8)          # trust comes back slower than it went
            self.repaired = self.repaired or "empathy" in heard.signals
        self.trust = max(0, min(100, self.trust + min(up, 16) - min(down, 32)))
        if m := NAME.search(heard.text):
            if m[1] not in NOT_NAMES:
                self.name = m[1]
        if not (heard.signals & set(HARD)):
            for s in ("privacy", "comfort", "choice", "backing_off"):
                if s in heard.signals and s not in self.offers:
                    self.offers.append(s)
        return self.trust - before

    def may_agree(self, heard: Heard) -> bool:
        """She says yes only when she trusts them, was asked, and has something to hold on to."""
        return (
            self.trust >= 72
            and heard.tone == "respectful"
            and bool({"asking", "choice"} & heard.signals)
            and bool({"privacy", "comfort"} & set(self.offers))
        )
