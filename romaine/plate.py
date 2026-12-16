"""The plate: half non-starchy veg, a quarter whole grain or starch, a quarter protein.

Picked tips fill the parts. Anything empty gets a suggested fix: the best tip
at this place, for this ranking, that fills it and doesn't contradict a pick.
"""
from dataclasses import dataclass, field
from decimal import Decimal

from .carbs import (CARB_GRAMS, CARB_NOTE, CARB_OVER_LINE, CARB_SERVINGS_PER_MEAL, grams,
                    servings_label)
from .models import Priority, Tip
from .ranking import INSULIN_WARNING, STARCH_SUGAR_NOTE, blocked_by

VEG, STARCH, PROTEIN = Tip.PlatePart.VEG, Tip.PlatePart.STARCH, Tip.PlatePart.PROTEIN
PARTS = [VEG, STARCH, PROTEIN]

PART_NAMES = {VEG: "Vegetables (half)", STARCH: "Starch (a quarter)",
              PROTEIN: "Protein (a quarter)"}

MISSING_LINES = {
    VEG: "Half the plate is empty. The vegetables are waiting by the phone.",
    STARCH: "No starch yet. A small one is fine. A quarter, not a takeover.",
    PROTEIN: "No protein yet. Something to keep you full past four o'clock.",
}
NO_FIX_LINE = "Nothing here fills it. That's all right. Do what you can."
EMPTY_LINE = "Your plate is empty. Tap a food below to put it on the plate."
FULL_LINE = "Full plate. Romaine is calm. Romaine is always calm, but now more so."
STAR_LINE = "Enjoy every bite. Romaine moved the lighter choices up for the rest of the meal."
STAR_CARB_OVER_LINE = ("Your treat brought a lot of carbs. That's fine on a special occasion. "
                       "Keep the rest light.")

@dataclass
class PlatePart:
    key: str
    name: str
    tips: list = field(default_factory=list)   # picked Tips filling this part
    fix: object = None                          # RankedTip suggestion, or None
    line: str = ""                              # Romaine's comment when empty

    @property
    def filled(self):
        return bool(self.tips)


@dataclass
class Plate:
    parts: list
    picked: list          # every picked Tip at this place, in ranked order
    notes: list           # sugar note / insulin warning, as they apply

    @property
    def star(self):
        """Today's star food, if one is picked."""
        return next((t for t in self.picked if t.is_star), None)

    @property
    def star_line(self):
        return STAR_LINE if self.star else ""

    @property
    def on_plate(self):
        """Picked food that fills a part of the plate (the star is shown on its own)."""
        return [t for t in self.picked if t.fills != Tip.PlatePart.NONE and not t.is_star]

    @property
    def asking_for(self):
        """Picked requests that add no food: "Water instead of soda", "No bun"."""
        return [t for t in self.picked if t.fills == Tip.PlatePart.NONE and not t.is_star]

    @property
    def missing(self):
        return [p for p in self.parts if not p.filled]

    @property
    def is_empty(self):
        return not self.picked

    @property
    def is_full(self):
        return not self.missing

    @property
    def summary(self):
        if self.is_empty:
            return EMPTY_LINE
        if self.is_full:
            return FULL_LINE
        return ""

    @property
    def carb_servings(self):
        return sum((t.carb_servings for t in self.picked), Decimal(0))

    @property
    def carb_grams(self):
        return grams(self.carb_servings)

    @property
    def carb_label(self):
        return servings_label(self.carb_servings)

    @property
    def carbs_over(self):
        return self.carb_servings > CARB_SERVINGS_PER_MEAL

    @property
    def carb_over_line(self):
        if not self.carbs_over:
            return ""
        return STAR_CARB_OVER_LINE if self.star else CARB_OVER_LINE

    @property
    def carb_note(self):
        return CARB_NOTE

    @property
    def carb_target(self):
        return CARB_SERVINGS_PER_MEAL

    @property
    def carb_target_grams(self):
        return CARB_SERVINGS_PER_MEAL * CARB_GRAMS

    def part(self, key):
        return next(p for p in self.parts if p.key == key)


def build_plate(ranked, picked_ids, ranking, stars=()):
    """ranked: RankedTips for one place, best first. picked_ids: tapped tip ids.
    stars: the place's star foods (RankedTips); a picked one counts on the plate."""
    picked = [r.tip for r in [*stars, *ranked]
              if r.tip.pk in picked_ids and (r.tip.is_star or r.tip.fills != Tip.PlatePart.NONE)]
    celebrating = any(t.is_star for t in picked)
    parts = []
    for key in PARTS:
        part = PlatePart(key=key, name=PART_NAMES[key],
                         tips=[t for t in picked if t.fills == key])
        if not part.filled:
            part.line = MISSING_LINES[key]
            options = [r for r in ranked
                       if r.tip.fills == key and r.tip.pk not in picked_ids
                       and not r.off_limits and blocked_by(r.tip, picked) is None]
            if celebrating:  # star meal: suggest the lightest option (ties keep rank order)
                options.sort(key=lambda r: r.tip.carb_servings)
            part.fix = options[0] if options else None
            if part.fix is None:
                part.line += " " + NO_FIX_LINE
        parts.append(part)

    notes = []
    if any(t.fills == STARCH for t in picked) and Priority.SUGAR in ranking[:2]:
        notes.append(STARCH_SUGAR_NOTE)
    if any(t.is_low_carb for t in picked):
        notes.append(INSULIN_WARNING)
    return Plate(parts=parts, picked=picked, notes=notes)
