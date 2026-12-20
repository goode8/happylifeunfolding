import re
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.test import TestCase, override_settings

from .models import (DEFAULT_RANKING, SUGAR_BOTTOM_NOTE, SUGAR_TOP_NOTE, Place, Priority,
                     Tip)
from .ranking import (INSULIN_WARNING, STARCH_SUGAR_NOTE, blocked_by, clean_ranking,
                      move, rank_tips, tips_for)

M, S, W = Priority.MICROBIOME, Priority.SUGAR, Priority.WEIGHT
V, ST, PR, NO = Tip.PlatePart.VEG, Tip.PlatePart.STARCH, Tip.PlatePart.PROTEIN, Tip.PlatePart.NONE


def names(ranked):
    return [r.tip.name for r in ranked]


class BurgerPlaceMixin:
    """A small burger place with tips that pull in different directions."""

    def make_tip(self, name, m=0, s=0, w=0, **kw):
        return Tip.objects.create(
            place=self.place, name=name, say_this=f"{name}, please.", reason="Because.",
            helps_microbiome=m, helps_sugar=s, helps_weight=w, **kw)

    def setUp(self):
        self.place = Place.objects.create(name="Burger place", slug="test-burger")
        t = self.make_tip
        self.skip_bun = t("Skip the bun", s=3, w=2, is_low_carb=True, conflict_group="bun")
        self.wg_bun = t("Whole-grain bun", m=1, s=1, fills=ST, conflict_group="bun")
        self.salad = t("Add a side salad", m=2, s=2, w=2, fills=V, conflict_group="fries")
        self.potato = t("Baked potato instead of fries", m=1, w=2, fills=ST, conflict_group="fries")
        self.bean = t("Bean burger", m=2, fills=PR, protein_kind="plant")
        self.chicken = t("Grilled chicken", s=1, w=3, fills=PR, protein_kind="animal")
        self.water = t("Water instead of soda", s=3, w=1)
        self.tips = list(self.place.tips.all())


class RankingChangesOrderTests(BurgerPlaceMixin, TestCase):

    def test_first_priority_puts_its_strongest_tip_on_top(self):
        for first in Priority.values:
            ranking = [first] + [p for p in DEFAULT_RANKING if p != first]
            top = rank_tips(self.tips, ranking)[0].tip
            best = max(tip.helps(first) for tip in self.tips)
            self.assertEqual(top.helps(first), best, f"{first} first -> {top.name}")

    def test_every_first_choice_gives_a_different_top_tip(self):
        tops = {}
        for first in Priority.values:
            ranking = [first] + [p for p in DEFAULT_RANKING if p != first]
            tops[first] = rank_tips(self.tips, ranking)[0].tip.name
        self.assertEqual(len(set(tops.values())), len(Priority.values), tops)

    def test_moving_one_priority_up_changes_the_list(self):
        before = names(rank_tips(self.tips, [M, S, W]))
        after = names(rank_tips(self.tips, [S, M, W]))  # sugar to the top
        self.assertNotEqual(before, after)

    def test_second_priority_breaks_ties(self):
        # Skip the bun and water both help sugar 3. Weight 2 vs 1 decides.
        order = names(rank_tips(self.tips, [S, W, M]))
        self.assertLess(order.index("Skip the bun"), order.index("Water instead of soda"))

    def test_lower_priorities_never_outvote_the_first(self):
        # Salad helps everything at 2; water helps sugar 3. Sugar first -> water wins.
        order = names(rank_tips(self.tips, [S, M, W]))
        self.assertLess(order.index("Water instead of soda"), order.index("Add a side salad"))

    def test_full_tie_falls_back_to_admin_order_then_name(self):
        a = self.make_tip("Zucchini", m=1, order=1)
        b = self.make_tip("Arugula", m=1, order=2)
        c = self.make_tip("Beets", m=1, order=2)
        self.assertEqual(names(rank_tips([c, b, a], DEFAULT_RANKING)),
                         ["Zucchini", "Arugula", "Beets"])

    def test_label_is_the_highest_ranked_priority_the_tip_helps(self):
        ranked = {r.tip.name: r for r in rank_tips(self.tips, [M, S, W])}
        self.assertEqual(ranked["Skip the bun"].helps, S)
        self.assertEqual(ranked["Add a side salad"].helps, M)
        self.assertEqual(ranked["Add a side salad"].helps_label, "Support a healthy microbiome")

    def test_only_three_priorities(self):
        self.assertEqual(Priority.values, ["sugar", "weight", "microbiome"])

    def test_weight_first_puts_lean_protein_on_top(self):
        order = names(rank_tips(self.tips, [W, S, M]))
        self.assertEqual(order[0], "Grilled chicken")


class NotesAndWarningsTests(BurgerPlaceMixin, TestCase):

    def notes(self, ranking):
        return {r.tip.name: r.sugar_note for r in rank_tips(self.tips, ranking)}

    def test_starch_sugar_note_when_sugar_is_first_or_second(self):
        for ranking in ([S, M, W], [M, S, W]):
            notes = self.notes(ranking)
            self.assertEqual(notes["Baked potato instead of fries"], STARCH_SUGAR_NOTE)
            self.assertEqual(notes["Whole-grain bun"], STARCH_SUGAR_NOTE)
            self.assertEqual(notes["Add a side salad"], "")

    def test_no_starch_note_when_sugar_is_last(self):
        for ranking in ([M, W, S], [W, M, S]):
            self.assertEqual(self.notes(ranking)["Baked potato instead of fries"], "")

    def test_insulin_warning_only_on_low_carb_tips(self):
        ranked = {r.tip.name: r for r in rank_tips(self.tips, DEFAULT_RANKING)}
        self.assertEqual(ranked["Skip the bun"].carb_warning, INSULIN_WARNING)
        self.assertEqual(ranked["Add a side salad"].carb_warning, "")


class RankingInputTests(TestCase):

    def test_clean_ranking_fixes_junk_repeats_and_gaps(self):
        self.assertEqual(clean_ranking(None), DEFAULT_RANKING)
        self.assertEqual(clean_ranking(["weight", "hacker", "weight"]),
                         ["weight", "sugar", "microbiome"])

    def test_default_order_is_sugar_weight_microbiome(self):
        self.assertEqual(DEFAULT_RANKING, ["sugar", "weight", "microbiome"])

    def test_move_up_down_and_edges(self):
        self.assertEqual(move([S, W, M], M, -1), [S, M, W])
        self.assertEqual(move([S, W, M], S, +1), [W, S, M])
        self.assertEqual(move([S, W, M], S, -1), [S, W, M])  # already top
        self.assertEqual(move([S, W, M], M, +1), [S, W, M])  # already bottom
        self.assertEqual(move([S, W, M], "cake", -1), [S, W, M])


class PlaceAndConflictTests(BurgerPlaceMixin, TestCase):

    def test_tips_for_skips_inactive_and_other_places(self):
        self.water.is_active = False
        self.water.save()
        other = Place.objects.create(name="Diner", slug="test-diner")
        Tip.objects.create(place=other, name="Diner thing", say_this="x", reason="x",
                           helps_sugar=3)
        got = names(tips_for(self.place, DEFAULT_RANKING))
        self.assertNotIn("Water instead of soda", got)
        self.assertNotIn("Diner thing", got)
        self.assertEqual(len(got), 6)

    def test_contradicting_tips_are_blocked(self):
        self.assertEqual(blocked_by(self.wg_bun, [self.skip_bun]), self.skip_bun)
        self.assertIsNone(blocked_by(self.salad, [self.skip_bun]))
        self.assertIsNone(blocked_by(self.skip_bun, [self.skip_bun]))


class TipValidationTests(BurgerPlaceMixin, TestCase):

    def test_potatoes_corn_rice_cannot_fill_the_veg_half(self):
        for name in ["Baked potato", "Side of corn", "Brown rice", "Fries"]:
            tip = Tip(place=self.place, name=name, say_this="x", reason="x",
                      helps_microbiome=1, fills=V)
            with self.assertRaises(ValidationError, msg=name):
                tip.full_clean()

    def test_potato_is_fine_as_starch_and_cauliflower_rice_is_veg(self):
        Tip(place=self.place, name="Baked potato", say_this="x", reason="x",
            helps_weight=1, fills=ST).full_clean()
        Tip(place=self.place, name="Cauliflower rice", say_this="x", reason="x",
            helps_sugar=2, fills=V).full_clean()
        Tip(place=self.place, name="Side salad instead of fries",
            say_this="Could I swap the fries for a side salad?", reason="x",
            helps_sugar=2, fills=V).full_clean()

    def test_tip_must_help_something(self):
        with self.assertRaises(ValidationError):
            Tip(place=self.place, name="Nothing", say_this="x", reason="x").full_clean()


# Templates use {% static %}; the hashed-filename storage needs collectstatic,
# so screen tests use plain storage.
PLAIN_STATIC = override_settings(STORAGES={
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
})


@PLAIN_STATIC
class RankScreenTests(TestCase):
    """Step 1: drag the cards or tap ▲▼. Starts in the usual order. No numbers."""
    URL = "/eat/"

    def order(self, response):
        return re.findall(r'<li class="rank-card" data-priority="(\w+)"', response.content.decode())

    def press(self, priority, direction):
        return self.client.post(self.URL + "move/",
                                {"priority": priority, "direction": direction}, follow=True)

    def save_order(self, *order):
        return self.client.post(self.URL + "order/", {"order": list(order)})

    def test_starts_in_the_usual_order_with_drag_and_buttons(self):
        r = self.client.get(self.URL)
        self.assertEqual(self.order(r), [S, W, M])
        self.assertContains(r, 'class="handle"', count=3)
        self.assertContains(r, 'aria-label="Move Lose weight up"')
        self.assertContains(r, "Sortable-1.15.2.min.js")
        self.assertContains(r, "Most important")
        self.assertContains(r, "Romaine Calm")
        self.assertContains(r, "Educational entertainment, not medical advice.")
        self.assertNotContains(r, "Beans have never betrayed anyone")  # one-liners are off
        self.assertNotContains(r, "plant-based")
        self.assertContains(r, 'href="/eat/how-you-eat/">Next: What do you eat?')
        self.assertContains(r, 'id="rank-reset-form" method="post" action="/eat/reset/" hidden')

    def test_cards_are_all_the_same_height(self):
        self.assertContains(self.client.get(self.URL), "grid-auto-rows: 1fr")

    def test_top_up_and_bottom_down_are_disabled(self):
        html = self.client.get(self.URL).content.decode()
        self.assertRegex(html, r'Move Keep my sugar in check up"\s+disabled')
        self.assertRegex(html, r'Move Support a healthy microbiome down"\s+disabled')

    def test_buttons_work_without_javascript(self):
        self.assertEqual(self.order(self.press(M, "up")), [S, M, W])
        self.assertEqual(self.order(self.press(S, "down")), [M, S, W])
        self.assertEqual(self.client.session["romaine_ranking"], [M, S, W])

    def test_drag_saves_the_whole_order(self):
        r = self.save_order(M, S, W)
        self.assertEqual(r.json()["ranking"], [M, S, W])
        self.assertTrue(r.json()["changed"])
        self.assertEqual(self.order(self.client.get(self.URL)), [M, S, W])

    def test_drag_save_cleans_junk(self):
        r = self.save_order(W, "cake", W)
        self.assertEqual(r.json()["ranking"], [W, S, M])

    def test_back_to_the_usual_order(self):
        self.save_order(M, S, W)
        r = self.client.post(self.URL + "reset/", follow=True)
        self.assertEqual(self.order(r), [S, W, M])

    def test_sugar_notes_follow_the_order(self):
        self.assertContains(self.client.get(self.URL), SUGAR_TOP_NOTE)
        r = self.save_order(W, M, S)
        self.assertEqual(r.json()["sugar_note"], SUGAR_BOTTOM_NOTE)
        page = self.client.get(self.URL)
        self.assertContains(page, "I&#x27;m not diabetic")
        self.assertNotContains(page, "I might be diabetic.")
        self.assertEqual(self.save_order(W, S, M).json()["sugar_note"], "")

    def test_get_is_refused(self):
        self.assertEqual(self.client.get(self.URL + "move/").status_code, 405)
        self.assertEqual(self.client.get(self.URL + "order/").status_code, 405)

    def test_name_comes_from_the_setting(self):
        with self.settings(ROMAINE_CALM_NAME="Lettuce Pray"):
            self.assertContains(self.client.get(self.URL), "Lettuce Pray")


class StarterDataTests(TestCase):
    """The starter places and tips, loaded by migration 0002."""

    def test_all_20_places_loaded(self):
        self.assertEqual(Place.objects.count(), 20)
        for slug in ["gas-station", "taco-truck", "american-diner", "italian", "coney-island",
                     "burger-custard-stand", "burger-place", "mexican", "chinese",
                     "sandwich-shop", "coffee-shop", "home", "pizza-place", "middle-eastern",
                     "breakfast-house", "fried-chicken", "buffet", "potluck"]:
            self.assertTrue(Place.objects.filter(slug=slug).exists(), slug)

    def test_every_tip_passes_the_admin_rules(self):
        for tip in Tip.objects.all():
            try:
                tip.full_clean()
            except ValidationError as e:
                self.fail(f"{tip}: {e}")

    def test_every_place_can_fill_each_part_of_the_plate(self):
        for place in Place.objects.all():
            fills = set(place.tips.values_list("fills", flat=True))
            self.assertTrue({"veg", "starch", "protein"} <= fills, place.name)

    def test_every_place_has_a_plant_protein(self):
        for place in Place.objects.all():
            self.assertTrue(place.tips.filter(protein_kind="plant").exists(), place.name)

    def test_every_place_reorders_when_the_top_priority_changes(self):
        for place in Place.objects.all():
            orders = set()
            for first in Priority.values:
                ranking = [first] + [p for p in DEFAULT_RANKING if p != first]
                orders.add(tuple(names(tips_for(place, ranking))))
            self.assertEqual(len(orders), len(Priority.values), place.name)

    def test_every_place_has_a_low_carb_tip_or_none_needed(self):
        # Every low-carb tip must carry the insulin warning when ranked.
        for place in Place.objects.all():
            for r in tips_for(place, DEFAULT_RANKING):
                self.assertEqual(bool(r.carb_warning), r.tip.is_low_carb)

    def test_conflict_groups_have_at_least_two_tips(self):
        from collections import Counter
        for place in Place.objects.all():
            groups = Counter(g for g in place.tips.values_list("conflict_group", flat=True) if g)
            lonely = [g for g, n in groups.items() if n < 2]
            self.assertEqual(lonely, [], place.name)


@PLAIN_STATIC
class PlaceAndTipScreenTests(TestCase):
    """Step 2 and 3 screens, using the starter data."""

    def tip_order(self, response):
        return re.findall(r'data-tip="([^"]+)"', response.content.decode())

    def test_places_page_lists_all_20_and_ranking_links_to_it(self):
        r = self.client.get("/eat/places/")
        self.assertContains(r, 'href="/eat/how-you-eat/"')  # back link
        self.assertEqual(len(re.findall(r"data-place=", r.content.decode())), 20)
        self.assertContains(r, "Coney Island")

    def test_changing_the_ranking_changes_the_tip_page(self):
        before = self.tip_order(self.client.get("/eat/places/burger-place/"))
        self.client.post("/eat/order/", {"order": [M, S, W]})
        after = self.tip_order(self.client.get("/eat/places/burger-place/"))
        self.assertNotEqual(before, after)
        html = self.client.get("/eat/places/burger-place/").content.decode()
        first_food = re.findall(r'data-tip="([^"]+)" data-food-tip', html)[0]
        self.assertEqual(first_food, "Side salad instead of fries")

    def test_tip_page_shows_say_this_reason_and_warnings(self):
        r = self.client.get("/eat/places/burger-place/")
        self.assertContains(r, "Could I get that with no bun")
        self.assertContains(r, "Helps: Keep my sugar in check")
        self.assertContains(r, INSULIN_WARNING)
        self.assertContains(r, STARCH_SUGAR_NOTE)   # sugar is on top by default

    def test_picking_a_tip_blocks_its_contradiction(self):
        place = Place.objects.get(slug="burger-place")
        salad = place.tips.get(name="Side salad instead of fries")
        potato = place.tips.get(name="Baked potato instead of fries")
        url = "/eat/places/burger-place/pick/"
        r = self.client.post(url, {"tip": salad.pk}, follow=True)
        self.assertContains(r, "Can't pick with “Side salad instead of fries”")
        self.client.post(url, {"tip": potato.pk})  # refused
        self.assertEqual(self.client.session["romaine_picked"], [salad.pk])
        self.client.post(url, {"tip": salad.pk})  # untap frees it up
        self.client.post(url, {"tip": potato.pk})
        self.assertEqual(self.client.session["romaine_picked"], [potato.pk])

    def test_tip_from_another_place_or_junk_is_ignored(self):
        other = Place.objects.get(slug="italian").tips.first()
        self.client.post("/eat/places/burger-place/pick/", {"tip": other.pk})
        self.client.post("/eat/places/burger-place/pick/", {"tip": "cake"})
        self.assertEqual(self.client.session.get("romaine_picked", []), [])

    def test_unknown_place_is_404(self):
        self.assertEqual(self.client.get("/eat/places/moon-base/").status_code, 404)


class PlateTests(BurgerPlaceMixin, TestCase):
    """Step 4: picked tips fill the plate; empty parts get a suggested fix."""

    def plate(self, picked, ranking=DEFAULT_RANKING):
        from .plate import build_plate
        return build_plate(rank_tips(self.tips, ranking), {t.pk for t in picked}, ranking)

    def test_empty_plate(self):
        plate = self.plate([])
        self.assertTrue(plate.is_empty)
        self.assertEqual(len(plate.missing), 3)

    def test_picks_fill_the_right_parts(self):
        plate = self.plate([self.salad, self.potato])
        self.assertTrue(plate.part("veg").filled)
        self.assertTrue(plate.part("starch").filled)
        self.assertEqual([p.key for p in plate.missing], ["protein"])

    def test_full_plate(self):
        plate = self.plate([self.salad, self.potato, self.bean])
        self.assertTrue(plate.is_full)
        self.assertIn("Full plate", plate.summary)

    def test_fix_follows_the_ranking(self):
        gut_fix = self.plate([self.salad], [M, S, W]).part("protein").fix
        weight_fix = self.plate([self.salad], [W, S, M]).part("protein").fix
        self.assertEqual(gut_fix.tip, self.bean)
        self.assertEqual(weight_fix.tip, self.chicken)

    def test_fix_never_contradicts_a_pick(self):
        # The potato blocks the salad (both "instead of fries"), so veg has no fix.
        self.assertIsNone(self.plate([self.potato]).part("veg").fix)
        self.assertEqual(self.plate([]).part("veg").fix.tip, self.salad)

    def test_no_fix_left_says_so(self):
        part = self.plate([self.potato]).part("veg")
        self.assertIsNone(part.fix)
        self.assertIn("That's all right", part.line)

    def test_tips_that_add_no_food_never_go_on_the_plate(self):
        plate = self.plate([self.skip_bun, self.water])
        self.assertTrue(plate.is_empty)

    def test_potato_is_starch_never_veg(self):
        plate = self.plate([self.potato])
        self.assertTrue(plate.part("starch").filled)
        self.assertFalse(plate.part("veg").filled)

    def test_sugar_note_on_plate_only_with_starch_and_sugar_top_two(self):
        self.assertIn(STARCH_SUGAR_NOTE, self.plate([self.potato], [S, W, M]).notes)
        self.assertIn(STARCH_SUGAR_NOTE, self.plate([self.potato], [W, S, M]).notes)
        self.assertNotIn(STARCH_SUGAR_NOTE, self.plate([self.potato], [W, M, S]).notes)
        self.assertNotIn(STARCH_SUGAR_NOTE, self.plate([self.salad], [S, W, M]).notes)

    def test_insulin_warning_when_a_low_carb_tip_is_picked(self):
        wrap = self.make_tip("Lettuce-wrap burger", s=3, fills=PR, protein_kind="animal",
                             is_low_carb=True)
        self.tips.append(wrap)
        self.assertIn(INSULIN_WARNING, self.plate([wrap]).notes)
        self.assertNotIn(INSULIN_WARNING, self.plate([self.salad]).notes)


@PLAIN_STATIC
class PlateScreenTests(TestCase):
    URL = "/eat/places/burger-place/"

    def pick(self, name, **extra):
        tip = Place.objects.get(slug="burger-place").tips.get(name=name)
        return self.client.post(self.URL + "pick/", {"tip": tip.pk, **extra})

    def html(self):
        return self.client.get(self.URL).content.decode()

    def test_empty_plate_invites_a_tap(self):
        html = self.html()
        self.assertIn("Your plate is empty", html)
        self.assertNotIn("data-filled", html)
        self.assertNotIn("data-missing", html)

    def test_picking_fills_the_drawing_and_shows_whats_missing(self):
        self.pick("Side salad instead of fries")
        html = self.html()
        self.assertIn('data-part="veg" data-filled', html)
        self.assertNotIn('data-part="starch" data-filled', html)
        self.assertIn('data-missing="starch"', html)
        self.assertIn('data-missing="protein"', html)
        self.assertNotIn('data-missing="veg"', html)

    def test_add_it_button_fills_the_gap_and_returns_to_the_plate(self):
        self.pick("Side salad instead of fries")
        fix = re.search(r'name="tip" value="(\d+)" data-fix="([^"]+)"', self.html())
        r = self.client.post(self.URL + "pick/", {"tip": fix.group(1), "from": "plate"})
        self.assertTrue(r["Location"].endswith("#plate"))
        self.assertNotIn('data-missing="starch"', self.html())

    def test_full_plate_message(self):
        for name in ["Side salad instead of fries", "Whole-grain bun", "Veggie or bean burger"]:
            self.pick(name)
        self.assertIn("Full plate", self.html())

    def test_microbiome_first_suggests_the_bean_burger(self):
        self.client.post("/eat/order/", {"order": [M, S, W]})
        self.pick("Side salad instead of fries")
        self.assertIn('data-fix="Veggie or bean burger"', self.html())


class FoodRuleTests(BurgerPlaceMixin, TestCase):
    """The "How do you eat?" answers: Never / Mostly not / Mostly / No rule."""

    def setUp(self):
        super().setUp()
        Tip.objects.filter(pk=self.chicken.pk).update(has_meat=True)
        Tip.objects.filter(pk__in=[self.bean.pk, self.wg_bun.pk]).update(is_processed=True)
        Tip.objects.filter(pk__in=[self.salad.pk, self.potato.pk]).update(is_whole_plant=True)
        Tip.objects.filter(pk=self.water.pk).update(has_sugar=True)  # pretend: sweet tea
        self.tips = list(self.place.tips.all())

    def test_clean_diet(self):
        from .ranking import clean_diet
        self.assertEqual(clean_diet(None), {f: "none" for f in
                         ["whole_plant", "processed", "meat", "eggs_dairy", "sugar"]})
        self.assertEqual(clean_diet({"meat": "good_idea"})["meat"], "none")  # old answer

    def test_answers_in_order(self):
        from .models import Rule
        self.assertEqual(Rule.labels, ["Never", "Mostly not", "Mostly", "No rule"])

    def test_never_goes_to_the_bottom_greyed(self):
        ranked = rank_tips(self.tips, [W, S, M], {"meat": "never"})
        self.assertEqual(ranked[-1].tip.name, "Grilled chicken")
        self.assertTrue(ranked[-1].off_limits)
        self.assertEqual(ranked[-1].food_note, "Has meat. You said never.")

    def test_mostly_not_sinks_below_the_rest_but_above_never(self):
        ranked = names(rank_tips(self.tips, [S, W, M],
                                 {"processed": "mostly", "meat": "never"}))
        self.assertEqual(ranked[-3:], ["Whole-grain bun", "Bean burger", "Grilled chicken"])

    def test_yes_please_moves_tips_up_with_a_note(self):
        plain = {r.tip.name: r for r in rank_tips(self.tips, [S, W, M])}
        yes = {r.tip.name: r for r in rank_tips(self.tips, [S, W, M], {"whole_plant": "yes"})}
        self.assertEqual(yes["Add a side salad"].score - plain["Add a side salad"].score, 24)
        self.assertEqual(yes["Add a side salad"].yes_note,
                         "Whole-food, plant-based. You said mostly.")
        # Weight first: salad (weight 2) passes skip-the-bun (weight 2) with the boost.
        before = names(rank_tips(self.tips, [W, S, M]))
        after = names(rank_tips(self.tips, [W, S, M], {"whole_plant": "yes"}))
        self.assertLess(after.index("Add a side salad"), before.index("Add a side salad"))

    def test_yes_please_never_beats_the_top_priority(self):
        # Sugar first: skip-the-bun (sugar 3) still beats the salad (sugar 2) + boost.
        after = names(rank_tips(self.tips, [S, W, M], {"whole_plant": "yes"}))
        self.assertLess(after.index("Skip the bun"), after.index("Add a side salad"))

    def test_yes_please_to_sugar_or_processed_does_nothing(self):
        plain = names(rank_tips(self.tips, [S, W, M]))
        self.assertEqual(names(rank_tips(self.tips, [S, W, M],
                                         {"sugar": "yes", "processed": "yes"})), plain)

    def test_never_whole_plant_is_allowed_and_consistent(self):
        ranked = rank_tips(self.tips, [S, W, M], {"whole_plant": "never"})
        self.assertTrue(all(r.off_limits for r in ranked[-2:]))

    def test_sugar_never_greys_sugary_tips(self):
        ranked = {r.tip.name: r for r in rank_tips(self.tips, [S, W, M], {"sugar": "never"})}
        self.assertTrue(ranked["Water instead of soda"].off_limits)
        self.assertIn("Has sugar or sweetener", ranked["Water instead of soda"].food_note)

    def test_plate_never_suggests_off_limits(self):
        from .plate import build_plate
        ranking = [W, S, M]
        ranked = rank_tips(self.tips, ranking, {"meat": "never", "processed": "never"})
        fix = build_plate(ranked, {self.salad.pk}, ranking).part("protein").fix
        self.assertIsNone(fix)  # chicken is meat, bean burger is processed


@PLAIN_STATIC
class FoodRuleScreenTests(TestCase):
    URL = "/eat/how-you-eat/"

    def test_five_foods_four_answers_each_no_rule_by_default(self):
        r = self.client.get(self.URL)
        html = r.content.decode()
        self.assertEqual(re.findall(r'data-food="(\w+)"', html),
                         ["whole_plant", "processed", "meat", "eggs_dairy", "sugar"])
        self.assertEqual(html.count('type="radio"'), 20)
        self.assertEqual(len(re.findall(r'value="none"\s+checked', html)), 5)
        first = html[html.index('data-food="meat"'):]
        self.assertLess(first.index(">Mostly<"), first.index("No rule"))
        self.assertContains(r, "Sugar and artificial sweeteners")
        self.assertContains(r, "Whole-food, plant-based")
        self.assertNotContains(r, "vegan")

    def test_flow_priorities_then_how_you_eat_then_places(self):
        self.assertContains(self.client.get("/eat/"),
                            'href="/eat/how-you-eat/">Next: What do you eat?')
        self.assertContains(self.client.get(self.URL), "Next: Where are you eating?")
        r = self.client.post(self.URL, {"meat": "never"})
        self.assertTrue(r["Location"].endswith("/eat/places/"))

    def test_saved_answers_show_on_the_tips_page(self):
        self.client.post(self.URL, {"meat": "never", "processed": "mostly",
                                    "whole_plant": "yes"})
        tips = self.client.get("/eat/places/burger-place/")
        self.assertContains(tips, "Never: Meat, chicken and fish. Mostly not: Processed food. "
                                  "Mostly: Whole-food, plant-based.")
        html = tips.content.decode()
        order = re.findall(r'data-tip="([^"]+)"', html)
        self.assertEqual(set(order[-2:]), {"Single patty, not double", "Grilled chicken, not fried"})
        self.assertIn("data-off-limits", html)
        self.assertIn("Whole-food, plant-based. You said mostly.", html)
        self.assertNotIn('data-fix="Single patty', html)

    def test_never_tip_needs_an_exception(self):
        self.client.post(self.URL, {"meat": "never"})
        chicken = Place.objects.get(slug="burger-place").tips.get(name="Grilled chicken, not fried")
        self.client.post("/eat/places/burger-place/pick/", {"tip": chicken.pk})
        self.assertEqual(self.client.session.get("romaine_picked", []), [])
        self.client.post("/eat/places/burger-place/pick/",
                         {"tip": chicken.pk, "exception": "1"})
        self.assertEqual(self.client.session["romaine_picked"], [chicken.pk])

    def test_make_an_exception_button_and_plate(self):
        self.client.post(self.URL, {"meat": "never"})
        url = "/eat/places/burger-place/"
        html = self.client.get(url).content.decode()
        start = html.index('data-tip="Grilled chicken, not fried"')
        block = html[start:html.index("</section>", start)]
        self.assertIn("data-off-limits", block)
        self.assertIn("Make an exception", block)
        self.assertIn('name="exception" value="1"', block)

        chicken = Place.objects.get(slug="burger-place").tips.get(name="Grilled chicken, not fried")
        self.client.post(url + "pick/", {"tip": chicken.pk, "exception": "1"})
        html = self.client.get(url).content.decode()
        start = html.index('data-tip="Grilled chicken, not fried"')
        block = html[start:html.index("</section>", start)]
        self.assertNotIn("data-off-limits", block)
        self.assertIn("✓ On my plate (tap to remove)", block)
        self.assertIn('data-part="protein" data-filled', html)

    def test_exception_still_respects_contradictions(self):
        self.client.post(self.URL, {"meat": "never"})
        tips = Place.objects.get(slug="burger-place").tips
        veggie = tips.get(name="Veggie or bean burger")
        chicken = tips.get(name="Grilled chicken, not fried")   # same "patty" group
        self.client.post("/eat/places/burger-place/pick/", {"tip": veggie.pk})
        self.client.post("/eat/places/burger-place/pick/",
                         {"tip": chicken.pk, "exception": "1"})
        self.assertEqual(self.client.session["romaine_picked"], [veggie.pk])

    def test_starter_tips_are_tagged(self):
        place = Place.objects.get(slug="coney-island")
        coney = place.tips.get(name="One coney, not two")
        self.assertTrue(coney.has_meat and coney.is_processed)
        lentil = place.tips.get(name="Cup of lentil soup")
        self.assertFalse(lentil.has_meat)
        self.assertTrue(lentil.is_whole_plant)
        self.assertTrue(Place.objects.get(slug="potluck").tips.get(name="A sliver of cake").has_sugar)
        for tip in Tip.objects.filter(is_whole_plant=True):
            self.assertFalse(tip.has_meat or tip.has_eggs_dairy or tip.is_processed, tip)


@PLAIN_STATIC
class DietToneTests(TestCase):
    def test_plant_based_colors_are_flipped(self):
        from .models import Food, Rule
        from .views import rule_tone
        self.assertEqual(rule_tone(Food.WHOLE_PLANT, Rule.NEVER), "red")
        self.assertEqual(rule_tone(Food.WHOLE_PLANT, Rule.YES), "green")
        for food in (Food.PROCESSED, Food.MEAT, Food.EGGS_DAIRY, Food.SUGAR):
            self.assertEqual(rule_tone(food, Rule.NEVER), "green")
            self.assertEqual(rule_tone(food, Rule.YES), "red")
        for food in Food.values:
            self.assertEqual(rule_tone(food, Rule.MOSTLY), "yellow")
            self.assertEqual(rule_tone(food, Rule.NONE), "grey")

    def test_pills_carry_their_tone(self):
        html = self.client.get("/eat/how-you-eat/").content.decode()
        self.assertEqual(html.count('data-tone="grey"'), 5)
        self.assertEqual(html.count('data-tone="green"'), 5)


@PLAIN_STATIC
class ReminderTests(TestCase):
    def setUp(self):
        self.home = Place.objects.get(slug="home")
        self.reminder = self.home.tips.get(name="Use a smaller plate")
        self.url = f"/eat/places/{self.home.slug}/"

    def test_starter_reminders_are_marked(self):
        self.assertTrue(self.reminder.is_reminder)
        self.assertFalse(Tip.objects.get(place__slug="coney-island",
                                         name="Dressing on the side").is_reminder)

    def test_reminder_cannot_go_on_the_plate(self):
        self.client.post(self.url + "pick/", {"tip": self.reminder.pk})
        self.assertNotIn(self.reminder.pk, self.client.session.get("romaine_picked", []))

    def test_reminder_shows_without_a_button(self):
        html = self.client.get(self.url).content.decode()
        start = html.index('data-tip="Use a smaller plate"')
        block = html[start:html.index("</section>", start)]
        self.assertIn("data-reminder", block)
        self.assertNotIn("<button", block)

    def test_tips_are_said_not_added(self):
        coney = Place.objects.get(slug="coney-island")
        water = coney.tips.get(name="Water instead of pop")
        url = f"/eat/places/{coney.slug}/"
        html = self.client.get(url).content.decode()
        start = html.index('data-tip="Water instead of pop"')
        block = html[start:html.index("</section>", start)]
        self.assertIn("data-say-tip", block)
        self.assertNotIn("<button", block)
        self.assertNotIn("Add to my order", html)
        self.client.post(url + "pick/", {"tip": water.pk})
        self.assertEqual(self.client.session.get("romaine_picked", []), [])

    def test_tips_come_first_top_three_then_see_all(self):
        html = self.client.get("/eat/places/coney-island/").content.decode()
        self.assertLess(html.index('id="tips"'), html.index('id="plate"'))
        top = html[html.index('id="tips"'):html.index('id="more-tips"')]
        self.assertEqual(top.count("data-say-tip"), 3)
        self.assertIn("See all tips (", html)
        # Every food card has "Add to my plate"; no tip card has a button.
        tips = html[html.index('id="tips"'):html.index('id="plate"')]
        self.assertNotIn("<button", tips)

    def test_a_reminder_on_the_plate_is_refused_by_admin_rules(self):
        self.reminder.fills = Tip.PlatePart.VEG
        with self.assertRaises(ValidationError):
            self.reminder.full_clean()


class ProcessedMeatAlcoholCholesterolTests(TestCase):
    def test_processed_meat_tips_name_the_cancer_risk(self):
        for slug in ("coney-island", "american-diner", "breakfast-house", "pizza-place",
                     "sandwich-shop", "home"):
            tips = Tip.objects.filter(place__slug=slug, reason__contains="colon cancer")
            self.assertEqual(tips.count(), 1, slug)

    def test_alcohol_skip_and_limit_contradict(self):
        for slug in ("burger-place", "italian", "mexican", "potluck", "home"):
            groups = set(Tip.objects.filter(place__slug=slug, conflict_group="alcohol")
                         .values_list("name", flat=True))
            self.assertEqual(groups, {"Skip the alcohol", "Just one drink, with food"}, slug)

    def test_one_drink_warns_about_low_blood_sugar(self):
        for tip in Tip.objects.filter(name="Just one drink, with food"):
            self.assertIn("low blood sugar", tip.reason)

    def test_skip_the_hot_dog_contradicts_ordering_one(self):
        coney = Tip.objects.filter(place__slug="coney-island", conflict_group="coney")
        self.assertEqual(coney.count(), 3)

    def test_cholesterol_line_on_plant_proteins(self):
        tips = Tip.objects.filter(reason__contains="Cholesterol only comes from animal foods")
        self.assertEqual(tips.count(), 2)
        self.assertFalse(tips.filter(protein_kind=Tip.ProteinKind.ANIMAL).exists())

    def test_home_versions_are_reminders(self):
        home = Tip.objects.filter(place__slug="home", name__in=[
            "Go easy on bacon, ham and lunch meat", "Skip the alcohol",
            "Just one drink, with food"])
        self.assertEqual(home.filter(is_reminder=True).count(), 3)


class SandwichShopTests(TestCase):
    def test_no_turkey_tip_and_three_fillings_that_contradict(self):
        shop = Tip.objects.filter(place__slug="sandwich-shop")
        self.assertFalse(shop.filter(name__icontains="turkey").exists())
        self.assertEqual(set(shop.filter(conflict_group="filling").values_list("name", flat=True)),
                         {"Hummus and veggie sandwich", "Veggie patty", "Tuna instead of deli meat"})

    def test_tuna_is_fish_not_processed(self):
        tuna = Tip.objects.get(place__slug="sandwich-shop", name="Tuna instead of deli meat")
        self.assertTrue(tuna.has_meat)
        self.assertFalse(tuna.is_processed)
        patty = Tip.objects.get(place__slug="sandwich-shop", name="Veggie patty")
        self.assertEqual(patty.protein_kind, Tip.ProteinKind.PLANT)
        self.assertFalse(patty.has_meat or patty.has_eggs_dairy)


@PLAIN_STATIC
class CarbCountTests(TestCase):
    def test_labels_and_grams(self):
        from decimal import Decimal
        from .carbs import carb_line, grams, servings_label
        self.assertEqual(servings_label(Decimal("1.5")), "1½")
        self.assertEqual(servings_label(Decimal("0.5")), "½")
        self.assertEqual(servings_label(Decimal("3")), "3")
        self.assertEqual(grams(Decimal("1.5")), 23)
        self.assertEqual(carb_line(Decimal("1")), "about 1 carb serving (about 15g)")
        self.assertEqual(carb_line(Decimal("2.5")), "about 2½ carb servings (about 38g)")

    def test_every_starch_tip_has_carbs(self):
        for tip in Tip.objects.filter(fills=Tip.PlatePart.STARCH):
            self.assertGreater(tip.carb_servings, 0, tip)

    def test_plate_adds_up_carbs(self):
        url = "/eat/places/italian/"
        tips = Place.objects.get(slug="italian").tips
        self.assertContains(self.client.get(url), "Carbs: about 0 of 3 servings")
        self.client.post(url + "pick/", {"tip": tips.get(name="Bean soup or minestrone").pk})
        html = self.client.get(url).content.decode()
        self.assertIn("Carbs: about 2 of 3 servings", html)
        self.assertIn("(about 30g of 45g)", html)
        self.assertNotIn("data-carbs-over", html)
        self.assertIn("use these numbers to dose insulin.", html)

        self.client.post(url + "pick/", {"tip": tips.get(name="Half portion of pasta").pk})
        html = self.client.get(url).content.decode()
        self.assertIn("Carbs: about 6 of 3 servings", html)
        self.assertIn("The starch is getting ambitious", html)

    def test_tip_shows_its_carbs(self):
        html = self.client.get("/eat/places/burger-place/").content.decode()
        start = html.index('data-tip="Baked potato instead of fries"')
        self.assertIn("Carbs: about 2½ carb servings (about 38g)",
                      html[start:html.index("</section>", start)])
        start = html.index('data-tip="Water instead of soda or diet soda"')
        self.assertNotIn("data-carb-line", html[start:html.index("</section>", start)])


class FiberTipTests(TestCase):
    def test_fiber_tips_are_there_and_whole_plant(self):
        names = {("burger-place", "Eat the potato skin"),
                 ("breakfast-house", "Berries and nuts on the oatmeal"),
                 ("buffet", "Beans on the salad"), ("home", "Whole fruit, not juice"),
                 ("home", "Leave the skins on"), ("home", "A spoon of ground flax or chia")}
        for slug, name in names:
            tip = Tip.objects.get(place__slug=slug, name=name)
            self.assertIn("fiber", tip.reason.lower(), name)
            self.assertTrue(tip.is_whole_plant, name)
            tip.full_clean()


@PLAIN_STATIC
class StarFoodTests(TestCase):
    URL = "/eat/places/burger-place/"

    def setUp(self):
        self.tips = Place.objects.get(slug="burger-place").tips
        self.fries = self.tips.get(name="A small fries", is_star=True)
        self.shake = self.tips.get(name="A kid-size shake", is_star=True)

    def pick(self, tip, **extra):
        self.client.post(self.URL + "pick/", {"tip": tip.pk, **extra})

    def test_every_place_has_a_star_and_stars_pass_admin_rules(self):
        for place in Place.objects.all():
            stars = place.tips.filter(is_star=True)
            self.assertTrue(stars.exists(), place)
            for s in stars:
                s.full_clean()
                self.assertFalse(s.is_reminder)

    def test_stars_have_their_own_section_not_the_tips_list(self):
        html = self.client.get(self.URL).content.decode()
        self.assertIn("⭐ Special occasion?</summary>", html)
        self.assertIn('data-star="A small fries"', html)
        self.assertNotIn('data-tip="A small fries"', html)

    def test_one_star_a_meal(self):
        self.pick(self.fries)
        self.pick(self.shake)
        self.assertEqual(self.client.session["romaine_picked"], [self.shake.pk])

    def test_star_ignores_never_rules(self):
        self.client.post("/eat/how-you-eat/", {"sugar": "never", "eggs_dairy": "never"})
        self.pick(self.shake)
        self.assertEqual(self.client.session["romaine_picked"], [self.shake.pk])

    def test_star_shows_on_plate_and_counts_carbs(self):
        self.pick(self.fries)
        html = self.client.get(self.URL).content.decode()
        self.assertIn("⭐ Special occasion treat: A small fries.", html)
        self.assertIn("Carbs: about 2½ of 3 servings", html)
        self.assertIn('data-part="starch" data-filled', html)
        self.assertNotIn("On it: A small fries", html)

    def test_star_moves_light_tips_up(self):
        from .ranking import tips_for
        place = Place.objects.get(slug="burger-place")
        names = lambda celebrating: [r.tip.name for r in
                                     tips_for(place, [Priority.MICROBIOME, S, W],
                                              celebrating=celebrating)]
        normal, star = names(False), names(True)
        self.assertNotEqual(normal, star)
        self.assertLess(star.index("Water instead of soda or diet soda"), normal.index("Water instead of soda or diet soda"))
        self.assertGreater(star.index("Whole-grain bun"), normal.index("Whole-grain bun"))

    def test_star_meal_shows_light_notes_and_lightest_fix(self):
        self.pick(self.shake)
        html = self.client.get(self.URL).content.decode()
        self.assertIn("Light choice. Good company for your treat.", html)
        # Starch fix: whole-grain bun (2) beats the baked potato (2½).
        self.assertIn('data-fix="Whole-grain bun"', html)

    def test_star_over_carbs_line(self):
        self.pick(self.shake)
        self.pick(self.tips.get(name="Baked potato instead of fries"))
        html = self.client.get(self.URL).content.decode()
        self.assertIn("Your treat brought a lot of carbs", html)


@PLAIN_STATIC
class CarbFootnoteTests(TestCase):
    def test_carb_line_has_asterisk_and_note_is_at_the_bottom(self):
        html = self.client.get("/eat/places/italian/").content.decode()
        self.assertIn('servings<a href="#carb-note" class="footnote-mark"', html)
        note = html.index('id="carb-note"')
        self.assertIn("*Based on 3 servings of 15 grams of carbs each.", html[note:])
        self.assertGreater(note, html.index('class="nav-links"'))
        self.assertGreater(note, html.index('id="stars"'))


class LighterTreatTests(TestCase):
    def test_no_cheesecake(self):
        self.assertFalse(Tip.objects.filter(name__icontains="cheesecake").exists())

    def test_treat_carbs_round_up(self):
        self.assertEqual(Tip.objects.get(name="A kid-size shake").carb_servings, Decimal("6"))
        self.assertEqual(Tip.objects.get(name="A cookie", is_star=True).carb_servings, Decimal("3"))

    def test_no_dare_jokes(self):
        self.assertFalse(Tip.objects.filter(reason__icontains="dare").exists())
        self.assertFalse(Tip.objects.filter(reason__icontains="bad marriage").exists())

    def test_cream_sauce_reason(self):
        self.assertEqual(Tip.objects.get(name="Red sauce, not cream sauce").reason,
                         "Cream sauce is rich and high in calories. Consider red sauce every time.")


class WalkItOffTests(TestCase):
    def test_walk_minutes_and_line(self):
        from .walking import walk_line, walk_minutes
        self.assertEqual(walk_minutes(230), 45)
        self.assertEqual(walk_minutes(500), 100)
        self.assertEqual(walk_line(230),
                         "About 230 calories. That's about 45 minutes of brisk walking (2¼ miles).")
        self.assertEqual(walk_line(500),
                         "About 500 calories. That's about 1 hour 40 minutes of brisk walking (5 miles).")
        self.assertEqual(walk_line(150), "About 150 calories. That's about 30 minutes of brisk walking (1½ miles).")

    def test_every_treat_has_calories(self):
        self.assertFalse(Tip.objects.filter(is_star=True, calories=0).exists())

    @PLAIN_STATIC
    def test_treats_show_walk_time_and_footnote(self):
        html = self.client.get("/eat/places/burger-place/").content.decode()
        self.assertIn("🚶 About 230 calories. That&#x27;s about 45 minutes of brisk walking", html)
        self.assertIn('href="#walk-note"', html)
        self.assertIn('id="walk-note"', html)
        self.assertIn("older adult who weighs 200 pounds", html)


class IndianTests(TestCase):
    def test_indian_comes_after_middle_eastern_with_plant_mains_and_treats(self):
        names = list(Place.objects.values_list("slug", flat=True))
        self.assertEqual(names.index("indian"), names.index("middle-eastern") + 1)
        tips = Tip.objects.filter(place__slug="indian")
        self.assertTrue(tips.get(name="Dal").is_whole_plant)
        self.assertEqual(tips.get(name="Tandoori chicken").fills, Tip.PlatePart.PROTEIN)
        self.assertEqual(tips.filter(is_star=True).count(), 2)
        self.assertFalse(tips.filter(is_star=True, calories=0).exists())
