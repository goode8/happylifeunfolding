from django.contrib import admin

from .models import Place, Tip


class TipInline(admin.TabularInline):
    model = Tip
    extra = 0
    fields = ["order", "name", "fills", "protein_kind", "is_low_carb",
              "conflict_group", "is_active"]
    show_change_link = True


@admin.register(Place)
class PlaceAdmin(admin.ModelAdmin):
    list_display = ["name", "order", "is_active"]
    list_editable = ["order", "is_active"]
    prepopulated_fields = {"slug": ["name"]}
    inlines = [TipInline]


@admin.register(Tip)
class TipAdmin(admin.ModelAdmin):
    list_display = ["name", "place", "fills", "helps_microbiome", "helps_sugar",
                    "helps_weight", "carb_servings", "is_low_carb", "is_active"]
    list_filter = ["place", "fills", "is_star", "is_reminder", "protein_kind", "is_low_carb", "is_whole_plant",
                   "is_processed", "has_meat", "has_eggs_dairy", "has_sugar", "is_active"]
    search_fields = ["name", "say_this", "reason"]
    fieldsets = [
        (None, {"fields": ["place", "name", "say_this", "reason", "order", "is_active"]}),
        ("Which priorities it helps", {"fields": [
            "helps_sugar", "helps_weight", "helps_microbiome"]}),
        ("Plate and rules", {"fields": [
            "fills", "carb_servings", "is_star", "is_reminder", "protein_kind", "is_low_carb",
            "conflict_group"]}),
        ("What the food contains", {"fields": [
            "is_whole_plant", "is_processed", "has_meat", "has_eggs_dairy",
            "has_sugar"]}),
    ]
