"""Sort a place's tips by the person's ranking of the four priorities.

Plain functions, no requests or templates, so they're easy to test.
"""
from dataclasses import dataclass

from .carbs import carb_line
from .walking import walk_line
from .models import (DEFAULT_RANKING, FOOD_FIELD, FOOD_SHORT, YES_COUNTS, Food, Priority,
                     Rule, Tip)

# Each tip helps each priority 0–3. Weights are powers of 4, so the #1
# priority always decides the order; #2 only breaks ties, then #3, then #4.
POSITION_WEIGHTS = (64, 16, 4, 1)

# "Mostly" (yes) to a food: tips with it gain about what a #2-priority point is
# worth. Never enough to beat the #1 priority.
YES_BOOST = 24
RULE_STRENGTH = {Rule.NEVER: 2, Rule.MOSTLY: 1}

INSULIN_WARNING = ("If you take insulin or pills that can cause low blood sugar, "
                   "talk to your care team before cutting carbs.")
STARCH_SUGAR_NOTE = ("Even a baked potato can still raise blood sugar. "
                     "Keep starch to a quarter of the plate.")


@dataclass
class RankedTip:
    tip: Tip
    score: int
    helps: str               # the priority (value) this tip is shown as helping
    sugar_note: str = ""     # STARCH_SUGAR_NOTE when it applies
    carb_warning: str = ""   # INSULIN_WARNING on low-carb tips
    food_rule: str = Rule.NONE   # strictest "How do you eat?" rule this tip breaks
    food_note: str = ""          # e.g. "Has meat. You said never."
    yes_note: str = ""           # e.g. "Whole-food, plant-based. You said mostly."
    light_note: str = ""         # when a star is picked: a light choice to pair with it

    @property
    def off_limits(self):
        """Shown greyed at the bottom; can't be added or suggested."""
        return self.food_rule == Rule.NEVER

    @property
    def helps_label(self):
        return Priority(self.helps).label

    @property
    def carb_line(self):
        """e.g. "about 2 carb servings (about 30g)", or "" when it adds none."""
        return carb_line(self.tip.carb_servings) if self.tip.carb_servings else ""

    @property
    def walk_line(self):
        """e.g. "About 230 calories. That's about 45 minutes of brisk walking (2¼ miles)."""
        return walk_line(self.tip.calories) if self.tip.calories else ""


def clean_ranking(raw):
    """Turn whatever came from the session or a form into a valid ranking.

    Keeps known priorities in the given order, drops junk and repeats, and
    adds any missing ones at the end in default order.
    """
    ranking = []
    for item in raw or []:
        if item in Priority.values and item not in ranking:
            ranking.append(item)
    ranking += [p for p in DEFAULT_RANKING if p not in ranking]
    return ranking


def move(ranking, priority, direction):
    """Move one priority up (-1) or down (+1). The ▲▼ buttons use this."""
    ranking = clean_ranking(ranking)
    if priority in ranking:
        i = ranking.index(priority)
        j = i + direction
        if 0 <= j < len(ranking):
            ranking[i], ranking[j] = ranking[j], ranking[i]
    return ranking


def clean_diet(raw):
    """{food: rule} for all three foods; anything unknown becomes "No rule"."""
    raw = raw if isinstance(raw, dict) else {}
    return {f: raw.get(f) if raw.get(f) in Rule.values else Rule.NONE for f in Food.values}


def food_rule(tip, diet):
    """The strictest Never/Mostly-not this tip runs into, and a note saying why."""
    worst, foods = Rule.NONE, []
    for food, rule in diet.items():
        if rule in RULE_STRENGTH and getattr(tip, FOOD_FIELD[food]):
            foods.append(FOOD_SHORT[food])
            if RULE_STRENGTH[rule] > RULE_STRENGTH.get(worst, 0):
                worst = rule
    if worst == Rule.NONE:
        return worst, ""
    said = {Rule.NEVER: "You said never.", Rule.MOSTLY: "You said mostly not."}[worst]
    return worst, " · ".join(foods) + ". " + said


def yes_foods(tip, diet):
    """Foods this tip has that the person said "Mostly" (yes) to (and that count)."""
    return [f for f in Food.values
            if diet[f] == Rule.YES and f in YES_COUNTS and getattr(tip, FOOD_FIELD[f])]


def tip_score(tip, ranking):
    return sum(w * tip.helps(p) for w, p in zip(POSITION_WEIGHTS, ranking))


def shown_helping(tip, ranking):
    """The highest-ranked priority this tip helps, so the label explains its spot."""
    for p in ranking:
        if tip.helps(p):
            return p
    return ranking[0]


# Star meals: once a star food is picked, the rest of the meal leans light.
# Tips that help sugar and weight move up; carbs push a tip down.
STAR_LIGHT_BOOST = 12      # per point of helps_sugar + helps_weight
STAR_CARB_PENALTY = 24     # per carb serving
LIGHT_NOTE = "Light choice. Good company for your treat."


def light_score(tip):
    return (STAR_LIGHT_BOOST * (tip.helps_sugar + tip.helps_weight)
            - int(STAR_CARB_PENALTY * tip.carb_servings))


def is_light(tip):
    return not tip.carb_servings and tip.helps_sugar + tip.helps_weight >= 3


def rank_tips(tips, ranking, diet=None, celebrating=False):
    """Return RankedTips sorted best-first for this ranking and food rules.
    celebrating: a star food is on the plate, so lighter tips move up."""
    ranking = clean_ranking(ranking)
    diet = clean_diet(diet)
    sugar_top_two = Priority.SUGAR in ranking[:2]

    ranked = []
    for tip in tips:
        rule, note = food_rule(tip, diet)
        yes = yes_foods(tip, diet) if rule == Rule.NONE else []
        ranked.append(RankedTip(
            tip=tip,
            score=tip_score(tip, ranking) + YES_BOOST * len(yes)
            + (light_score(tip) if celebrating and not tip.is_star else 0),
            light_note=LIGHT_NOTE if celebrating and not tip.is_star and is_light(tip) else "",
            food_rule=rule, food_note=note,
            yes_note=(" · ".join(FOOD_SHORT[f] for f in yes) + ". You said mostly.")
            if yes else "",
            helps=shown_helping(tip, ranking),
            sugar_note=STARCH_SUGAR_NOTE
            if sugar_top_two and tip.fills == Tip.PlatePart.STARCH else "",
            carb_warning=INSULIN_WARNING if tip.is_low_carb else "",
        ))

    def sort_key(r):
        # Plant-based first: every animal-protein tip sits below the rest,
        # so beans, lentils and tofu always come before meat.
        # "Never" tips go to the very bottom, "Mostly not" just above them.
        tier = {Rule.NEVER: 2, Rule.MOSTLY: 1}.get(r.food_rule, 0)
        return (tier, -r.score, r.tip.order, r.tip.name)

    return sorted(ranked, key=sort_key)


def tips_for(place, ranking, diet=None, celebrating=False):
    """Ranked active tips for a place (star foods are listed separately)."""
    return rank_tips(place.tips.filter(is_active=True, is_star=False), ranking, diet,
                     celebrating)


def stars_for(place, ranking, diet=None):
    """A place's star foods, in admin order, with their food-rule notes."""
    stars = rank_tips(place.tips.filter(is_active=True, is_star=True), ranking, diet)
    return sorted(stars, key=lambda r: (r.tip.order, r.tip.name))


def blocked_by(tip, chosen):
    """The already-chosen tip this one contradicts, or None."""
    if not tip.conflict_group:
        return None
    for other in chosen:
        if (other.pk != tip.pk and other.place_id == tip.place_id
                and other.conflict_group == tip.conflict_group):
            return other
    return None
