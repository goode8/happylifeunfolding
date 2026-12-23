from django.contrib import admin

from .models import Card, Note


@admin.register(Card)
class CardAdmin(admin.ModelAdmin):
    list_display = ["__str__", "is_open", "times_opened"]
    list_display_links = ["__str__"]
    list_editable = ["is_open"]
    readonly_fields = ["times_opened"]

    def has_add_permission(self, request):
        return not Card.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Note)
class NoteAdmin(admin.ModelAdmin):
    list_display = ["name", "short_message", "sent", "is_read"]
    list_editable = ["is_read"]
    list_filter = ["is_read"]
    readonly_fields = ["name", "message", "sent"]

    @admin.display(description="Note")
    def short_message(self, obj):
        return obj.message if len(obj.message) <= 80 else obj.message[:80] + "…"

    def has_add_permission(self, request):
        return False
