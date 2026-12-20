from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from .models import (DEFAULT_RANKING, SUGAR_BOTTOM_NOTE, SUGAR_TOP_NOTE,
                     Food, Place, Priority, Rule, Tip)
from .plate import build_plate
from .walking import WALK_NOTE
from .ranking import (blocked_by, clean_diet, clean_ranking, move, rank_tips, stars_for,
                      tips_for)

SESSION_KEY = "romaine_ranking"


def app_name():
    return getattr(settings, "ROMAINE_CALM_NAME", "Romaine Calm")


def get_ranking(request):
    """The person's order, or the usual one (sugar, weight, microbiome)."""
    return clean_ranking(request.session.get(SESSION_KEY))


DIET_KEY = "romaine_diet"


def get_diet(request):
    return clean_diet(request.session.get(DIET_KEY))


def diet_summary(diet):
    """e.g. "Never: Meat, chicken and fish. Mostly not: Processed food." """
    parts = []
    for rule in (Rule.NEVER, Rule.MOSTLY, Rule.YES):
        foods = [Food(f).label for f, r in diet.items() if r == rule]
        if foods:
            parts.append(f"{Rule(rule).label}: {', '.join(foods)}.")
    return " ".join(parts)


# Light judgment on the answer pills. Plant-based is the good one, so its colors flip.
GOOD, SO_SO, NOT_GREAT, NEUTRAL = "green", "yellow", "red", "grey"
PLANT_TONES = {Rule.NEVER: NOT_GREAT, Rule.MOSTLY: SO_SO, Rule.YES: GOOD, Rule.NONE: NEUTRAL}
OTHER_TONES = {Rule.NEVER: GOOD, Rule.MOSTLY: SO_SO, Rule.YES: NOT_GREAT, Rule.NONE: NEUTRAL}


def rule_tone(food, rule):
    return (PLANT_TONES if food == Food.WHOLE_PLANT else OTHER_TONES)[rule]


def diet(request):
    """Step 2, "How do you eat?" Five foods, four answers each. Kept in the session."""
    if request.method == "POST":
        request.session[DIET_KEY] = clean_diet(
            {f: request.POST.get(f) for f in Food.values})
        return redirect("romaine:places")
    current = get_diet(request)
    foods = [{"key": f, "label": Food(f).label, "current": current[f],
              # Never · Mostly not · Mostly · No rule
              "choices": [{"value": v, "label": l, "tone": rule_tone(f, v)}
                          for v, l in Rule.choices]}
             for f in Food.values]
    return render(request, "romaine/diet.html", {"app_name": app_name(), "foods": foods})


def sugar_note(ranking):
    if ranking[0] == Priority.SUGAR:
        return SUGAR_TOP_NOTE
    if ranking[-1] == Priority.SUGAR:
        return SUGAR_BOTTOM_NOTE
    return ""


def rank(request):
    """Step 1: drag the cards (or use ▲▼) so the most important is on top."""
    ranking = get_ranking(request)
    cards = [{"key": p, "label": Priority(p).label,
              "is_first": i == 0, "is_last": i == len(ranking) - 1}
             for i, p in enumerate(ranking)]
    return render(request, "romaine/rank.html", {
        "app_name": app_name(), "cards": cards, "sugar_note": sugar_note(ranking),
        "changed": ranking != DEFAULT_RANKING,
    })


@require_POST
def rank_move(request):
    """No-JavaScript fallback for the ▲▼ buttons."""
    direction = {"up": -1, "down": 1}.get(request.POST.get("direction"))
    ranking = get_ranking(request)
    if direction:
        ranking = move(ranking, request.POST.get("priority"), direction)
        request.session[SESSION_KEY] = ranking
    return redirect("romaine:rank")


@require_POST
def rank_order(request):
    """Save the whole order after a drag or a ▲▼ tap, without reloading."""
    ranking = clean_ranking(request.POST.getlist("order"))
    request.session[SESSION_KEY] = ranking
    return JsonResponse({"ranking": ranking, "sugar_note": sugar_note(ranking),
                         "changed": ranking != DEFAULT_RANKING})


@require_POST
def rank_reset(request):
    request.session.pop(SESSION_KEY, None)
    return redirect("romaine:rank")


PICKED_KEY = "romaine_picked"   # tip ids the person tapped, all places


def places(request):
    """Step 2: where are you eating?"""
    return render(request, "romaine/places.html", {
        "app_name": app_name(), "places": Place.objects.filter(is_active=True)})


TOP_TIPS = 3   # tips shown before "See all tips"


def place_tips(request, slug):
    """Step 3: tips for this place, sorted by the person's ranking."""
    place = get_object_or_404(Place, slug=slug, is_active=True)
    ranking = get_ranking(request)
    picked_ids = set(request.session.get(PICKED_KEY, []))
    diet_rules = get_diet(request)
    stars = stars_for(place, ranking, diet_rules)
    celebrating = any(s.tip.pk in picked_ids for s in stars)
    ranked = tips_for(place, ranking, diet_rules, celebrating)
    plate = build_plate(ranked, picked_ids, ranking, stars)
    # Tips are words to say (nothing to add); food fills the plate.
    tip_rows = [{"r": r} for r in ranked if r.tip.fills == Tip.PlatePart.NONE]
    food_rows = [{"r": r, "picked": r.tip.pk in picked_ids,
                  "blocked_by": None if r.tip.pk in picked_ids
                  else blocked_by(r.tip, plate.picked)}
                 for r in ranked if r.tip.fills != Tip.PlatePart.NONE]
    return render(request, "romaine/tips.html", {
        "app_name": app_name(), "place": place, "plate": plate,
        "top_tips": tip_rows[:TOP_TIPS], "more_tips": tip_rows[TOP_TIPS:],
        "food_rows": food_rows,
        "top": Priority(ranking[0]).label, "diet_summary": diet_summary(diet_rules),
        "stars": [{"r": s, "picked": s.tip.pk in picked_ids} for s in stars],
        "walk_note": WALK_NOTE,
    })


@require_POST
def tip_toggle(request, slug):
    """Tap a tip to add it to (or take it off) the plate. Contradictions are refused,
    and "Never" tips need "Make an exception"."""
    place = get_object_or_404(Place, slug=slug, is_active=True)
    picked_ids = list(request.session.get(PICKED_KEY, []))
    try:
        tip = place.tips.get(pk=int(request.POST.get("tip", "")), is_active=True)
    except (ValueError, Tip.DoesNotExist):
        return redirect("romaine:place_tips", slug=slug)
    if not tip.is_star and tip.fills == Tip.PlatePart.NONE:  # tips are said, not added
        return redirect(reverse("romaine:place_tips", kwargs={"slug": slug}) + f"#tip-{tip.pk}")
    if tip.pk in picked_ids:
        picked_ids.remove(tip.pk)
    elif tip.is_star:
        # One star a meal: a new star replaces the old one. Food rules don't apply;
        # a star is a celebration on purpose.
        other_stars = set(place.tips.filter(is_star=True).values_list("pk", flat=True))
        picked_ids = [pk for pk in picked_ids if pk not in other_stars] + [tip.pk]
    else:
        chosen = list(place.tips.filter(pk__in=picked_ids))
        off_limits = rank_tips([tip], get_ranking(request), get_diet(request))[0].off_limits
        # A "Never" tip goes on only when she taps "Make an exception".
        exception = request.POST.get("exception") == "1"
        if blocked_by(tip, chosen) is None and (exception or not off_limits):
            picked_ids.append(tip.pk)
    request.session[PICKED_KEY] = picked_ids
    anchor = "plate" if request.POST.get("from") == "plate" else f"tip-{tip.pk}"
    return redirect(reverse("romaine:place_tips", kwargs={"slug": slug}) + f"#{anchor}")
