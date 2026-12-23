from django.db import models


class Card(models.Model):
    """The one holiday card. There is only ever one row (pk=1)."""
    is_open = models.BooleanField(
        "Card is on", default=True,
        help_text="Uncheck to turn the card off. The link then shows “Page not found”.")
    times_opened = models.PositiveIntegerField(
        default=0, help_text="How many times someone typed the password.")

    class Meta:
        verbose_name = "Card on/off switch"
        verbose_name_plural = "Card on/off switch"

    def __str__(self):
        return "On" if self.is_open else "Off"

    @classmethod
    def load(cls):
        return cls.objects.get_or_create(pk=1)[0]


class Note(models.Model):
    """A note sent back from the card page."""
    name = models.CharField(max_length=80)
    message = models.TextField(max_length=2000)
    sent = models.DateTimeField(auto_now_add=True)
    is_read = models.BooleanField("Read", default=False)

    class Meta:
        ordering = ["-sent"]

    def __str__(self):
        return f"{self.name}: {self.message[:40]}"
