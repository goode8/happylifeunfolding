"""Carb counting: 1 serving = 15g of carbs; many people aim for about 3 a meal (45g)."""
from decimal import ROUND_HALF_UP, Decimal

CARB_GRAMS = 15
CARB_SERVINGS_PER_MEAL = 3
CARB_OVER_LINE = "That's more than 3. The starch is getting ambitious. Swap one out?"
CARB_NOTE = ("*Based on 3 servings of 15 grams of carbs each. These are estimates, and "
             "your care team may give you a different number. "
             "Don't use these numbers to dose insulin.")


def grams(servings):
    """Carb servings to grams, rounded: 1.5 -> 23."""
    return int((Decimal(servings) * CARB_GRAMS).quantize(Decimal(1), ROUND_HALF_UP))


def servings_label(servings):
    """1.5 -> "1½", 0.5 -> "½", 2 -> "2"."""
    whole = int(servings)
    half = servings - whole >= Decimal("0.5")
    if half:
        return f"{whole}½" if whole else "½"
    return str(whole)


def carb_line(servings):
    """e.g. "about 1½ carb servings (about 23g)" for one tip."""
    word = "serving" if servings <= 1 else "servings"
    return f"about {servings_label(servings)} carb {word} (about {grams(servings)}g)"
