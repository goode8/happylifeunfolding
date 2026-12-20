import re

from django.core.exceptions import ValidationError
from django.db import models


class Priority(models.TextChoices):
    """The four things a person ranks. Order here is the default ranking."""
    SUGAR = "sugar", "Keep my sugar in check"
    WEIGHT = "weight", "Lose weight"
    MICROBIOME = "microbiome", "Support a healthy microbiome"


# Shown on the sugar card when it lands first or last.
SUGAR_TOP_NOTE = "I might be diabetic."
SUGAR_BOTTOM_NOTE = ("I'm not diabetic.")

DEFAULT_RANKING = [p.value for p in Priority]


class Food(models.TextChoices):
    """The "How do you eat?" page, between the priorities and the places."""
    WHOLE_PLANT = "whole_plant", "Whole-food, plant-based"
    PROCESSED = "processed", "Processed food"
    MEAT = "meat", "Meat, chicken and fish"
    EGGS_DAIRY = "eggs_dairy", "Eggs, dairy and butter"
    SUGAR = "sugar", "Sugar and artificial sweeteners"


class Rule(models.TextChoices):
    """Answers, in the order shown."""
    NEVER = "never", "Never"
    MOSTLY = "mostly", "Mostly not"
    YES = "yes", "Mostly"
    NONE = "none", "No rule"


FOOD_FIELD = {Food.WHOLE_PLANT: "is_whole_plant", Food.PROCESSED: "is_processed",
              Food.MEAT: "has_meat", Food.EGGS_DAIRY: "has_eggs_dairy",
              Food.SUGAR: "has_sugar"}
FOOD_SHORT = {Food.WHOLE_PLANT: "Whole-food, plant-based", Food.PROCESSED: "Processed",
              Food.MEAT: "Has meat", Food.EGGS_DAIRY: "Has eggs or dairy",
              Food.SUGAR: "Has sugar or sweetener"}
# "Mostly" (yes) moves tips up only for these. We don't push sugar or processed food.
YES_COUNTS = {Food.WHOLE_PLANT, Food.MEAT, Food.EGGS_DAIRY}

# Starchy foods that must never count toward the veg half of the plate.
STARCHY_WORDS = re.compile(r"\b(potato(es)?|fries|corn|rice|hash ?browns?|tots)\b", re.I)
# Things that sound starchy but are really veg, and starch being swapped
# away ("instead of fries", "skip the rice"), which isn't on the plate.
STARCHY_FALSE_ALARMS = re.compile(
    r"\b(cauliflower|broccoli) rice\b|\bbaby corn\b"
    r"|\b(instead of|in place of|rather than|no|skip|hold|without|swap|ditch)"
    r"(\s+the)?(\s+\w+){1,2}", re.I)


class Place(models.Model):
    """Where you're eating: burger place, Mexican, home, and so on."""
    name = models.CharField(max_length=60)
    slug = models.SlugField(unique=True)
    order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["order", "name"]

    def __str__(self):
        return self.name


class Tip(models.Model):
    class PlatePart(models.TextChoices):
        VEG = "veg", "Non-starchy veg (half the plate)"
        STARCH = "starch", "Whole grain or starch (a quarter)"
        PROTEIN = "protein", "Protein (a quarter)"
        NONE = "none", "Doesn't add to the plate"

    class ProteinKind(models.TextChoices):
        NONE = "none", "Not a protein"
        PLANT = "plant", "Plant (beans, lentils, tofu…)"
        ANIMAL = "animal", "Animal (meat, fish, eggs, cheese…)"

    class Strength(models.IntegerChoices):
        NONE = 0, "Doesn't help"
        LITTLE = 1, "Helps a little"
        HELPS = 2, "Helps"
        LOTS = 3, "Helps a lot"

    place = models.ForeignKey(Place, on_delete=models.CASCADE, related_name="tips")
    name = models.CharField(max_length=80, help_text='Short label, e.g. "Skip the bun".')
    say_this = models.CharField(
        max_length=200, help_text="The words to say to the server.")
    reason = models.CharField(max_length=200, help_text="One-line reason.")

    helps_microbiome = models.PositiveSmallIntegerField(
        choices=Strength.choices, default=0)
    helps_sugar = models.PositiveSmallIntegerField(choices=Strength.choices, default=0)
    helps_weight = models.PositiveSmallIntegerField(choices=Strength.choices, default=0)

    fills = models.CharField(
        max_length=10, choices=PlatePart.choices, default=PlatePart.NONE,
        help_text="Which part of the plate this tip fills. "
                  "Potatoes, corn and rice are always starch.")
    protein_kind = models.CharField(
        max_length=10, choices=ProteinKind.choices, default=ProteinKind.NONE)
    is_low_carb = models.BooleanField(
        default=False, help_text="Shows the insulin / low-blood-sugar warning beside it.")
    conflict_group = models.CharField(
        max_length=40, blank=True,
        help_text='Tips at the same place with the same group can\'t both be picked, '
                  'e.g. "bun" for "Skip the bun" and "Whole-grain bun".')

    has_meat = models.BooleanField(
        "Has meat, chicken or fish", default=False,
        help_text="The food this tip recommends contains it.")
    has_eggs_dairy = models.BooleanField("Has eggs, dairy or butter", default=False)
    is_processed = models.BooleanField("Is processed", default=False)
    has_sugar = models.BooleanField("Has sugar or artificial sweetener", default=False)
    is_whole_plant = models.BooleanField(
        "Is whole-food, plant-based", default=False,
        help_text="Veg, beans, whole grains, fruit, nuts. Nothing animal or processed.")

    carb_servings = models.DecimalField(
        max_digits=3, decimal_places=1, default=0,
        help_text="Carb servings in the food this tip adds. 1 serving = 15g of carbs. "
                  "An estimate, in halves (0.5, 1, 1.5…). Non-starchy veg count as 0.")
    calories = models.PositiveIntegerField(
        default=0,
        help_text="Rough calories in the food this tip adds. Used for the walk-it-off "
                  "time on special-occasion treats. Round up when unsure.")
    is_star = models.BooleanField(
        "Special-occasion treat", default=False,
        help_text="A treat for special occasions only, e.g. the fries or a slice of pie. "
                  "Shown in its own section. Picking one makes the rest of the meal lighter.")
    is_reminder = models.BooleanField(
        "Reminder to yourself", default=False,
        help_text='Nothing to order and nothing for the plate, e.g. "Use a smaller plate". '
                  "Shows as a tip with no button.")

    order = models.PositiveIntegerField(default=0, help_text="Tie-breaker. Lower comes first.")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["place", "order", "name"]

    def __str__(self):
        return f"{self.place}: {self.name}"

    def helps(self, priority):
        """How much (0–3) this tip helps one priority."""
        return getattr(self, f"helps_{priority}")

    def clean(self):
        errors = {}
        if not self.is_star and not any(self.helps(p) for p in Priority.values):
            errors["helps_microbiome"] = "A tip has to help at least one priority."
        if self.fills == self.PlatePart.VEG:
            text = STARCHY_FALSE_ALARMS.sub("", f"{self.name} {self.say_this}")
            if STARCHY_WORDS.search(text):
                errors["fills"] = ("Potatoes, corn and rice fill the starch quarter, "
                                   "never the veg half.")
        if self.protein_kind != self.ProteinKind.NONE and self.fills != self.PlatePart.PROTEIN:
            errors["protein_kind"] = 'Only tips that fill "Protein" can have a protein kind.'
        if self.is_star and self.is_reminder:
            errors["is_star"] = "A special-occasion treat is something you pick, not a reminder."
        if self.is_reminder and self.fills != self.PlatePart.NONE:
            errors["is_reminder"] = ("A reminder doesn't go on the plate. "
                                     'Set "fills" to "Doesn\'t add to the plate".')
        if errors:
            raise ValidationError(errors)
