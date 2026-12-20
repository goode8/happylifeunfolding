"""Walk-it-off times for treats: how long a brisk walk burns the treat's calories.

Assumes an older adult who weighs 200 lb, walking 3 miles an hour (20 minutes a
mile). That burns about 5.5 calories a minute (MET 3.5); we add 10% to the time
because older bodies burn a bit less than the formula says."""
from decimal import Decimal

CALORIES_PER_MINUTE = Decimal("5.56")
AGE_CUSHION = Decimal("1.1")
MINUTES_PER_MILE = 20
WALK_NOTE = ("†Walking times assume an older adult who weighs 200 pounds, walking "
             "3 miles an hour. Rough estimates. Everyone burns a little differently.")


def walk_minutes(calories):
    """Calories to minutes of brisk walking, to the nearest 5: 230 -> 45."""
    raw = Decimal(calories) / CALORIES_PER_MINUTE * AGE_CUSHION
    return max(5, int((raw / 5).quantize(Decimal(1))) * 5)


def _time(minutes):
    hours, mins = divmod(minutes, 60)
    parts = []
    if hours:
        parts.append(f"{hours} hour" + ("s" if hours > 1 else ""))
    if mins:
        parts.append(f"{mins} minutes")
    return " ".join(parts)


def _miles(minutes):
    """Quarter miles: 45 min -> "2¼"."""
    quarters = round(minutes * 4 / MINUTES_PER_MILE)
    whole, rest = divmod(quarters, 4)
    frac = {0: "", 1: "¼", 2: "½", 3: "¾"}[rest]
    if not whole:
        return frac or "¼"
    return f"{whole}{frac}"


def walk_line(calories):
    """e.g. "about 230 calories. About 45 minutes of brisk walking (2¼ miles)"."""
    minutes = walk_minutes(calories)
    miles = _miles(minutes)
    word = "mile" if miles in ("¼", "½", "¾", "1") else "miles"
    return (f"About {calories} calories. That's about {_time(minutes)} of brisk walking "
            f"({miles} {word}).")
