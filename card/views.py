"""The holiday card: one secret link, one shared password.

The video, cover drawing and story text live in settings.CARD_DIR, outside git
and outside /static/, so only someone who typed the password can load them.
"""
import re

from django import forms
from django.conf import settings
from django.core.cache import cache
from django.db.models import F
from django.http import FileResponse, Http404, HttpResponse, StreamingHttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.crypto import constant_time_compare
from django.views.decorators.http import require_http_methods, require_POST

from .models import Card, Note

UNLOCKED = "card_unlocked"
REMEMBER_FOR = 60 * 60 * 24 * 120          # stay unlocked about four months
MAX_TRIES = 10                             # wrong passwords per hour, per address
FILES = {"video.mp4": "video/mp4", "cover.png": "image/png"}
CHUNK = 64 * 1024
RANGE = re.compile(r"^bytes=(\d*)-(\d*)$")


class NoteForm(forms.Form):
    name = forms.CharField(label="Your name", max_length=80)
    message = forms.CharField(label="Your note", max_length=2000, widget=forms.Textarea(
        attrs={"rows": 4}))
    website = forms.CharField(required=False)   # hidden; only bots fill it in


def _private(response):
    """Keep search engines and shared caches away from every card response."""
    response["X-Robots-Tag"] = "noindex, nofollow, noarchive"
    response.setdefault("Cache-Control", "private, no-store")
    return response


def _open_card():
    """The Card row, or 404 if the card is switched off or has no password."""
    card = Card.load()
    if not settings.CARD_PASSWORD or not card.is_open:
        raise Http404
    return card


def _unlocked(request):
    return request.session.get(UNLOCKED) is True


def _normalize(text):
    """'Snow Man ' and 'snowman' both count."""
    return re.sub(r"\s+", "", text or "").lower()


def _client(request):
    # PythonAnywhere puts the visitor's address in X-Real-IP.
    return request.META.get("HTTP_X_REAL_IP") or request.META.get("REMOTE_ADDR", "")


def _story():
    """The story as (kind, text) blocks: 'h' for a heading, 'p' for a paragraph."""
    try:
        text = (settings.CARD_DIR / "story.txt").read_text(encoding="utf-8")
    except OSError:
        return []
    blocks = []
    for chunk in re.split(r"\n\s*\n", text.strip()):
        chunk = " ".join(chunk.split())
        if chunk.startswith("# "):
            continue                        # the title is already on the page
        if chunk.startswith("## "):
            blocks.append(("h", chunk[3:]))
        elif chunk:
            blocks.append(("p", chunk))
    return blocks


@require_http_methods(["GET", "POST"])
def card(request):
    card = _open_card()
    error = ""
    if request.method == "POST" and not _unlocked(request):
        key = f"card-tries:{_client(request)}"
        tries = cache.get(key, 0)
        if tries >= MAX_TRIES:
            error = "Too many tries. Please wait an hour and try again."
        elif constant_time_compare(_normalize(request.POST.get("password")),
                                   _normalize(settings.CARD_PASSWORD)):
            request.session.cycle_key()
            request.session[UNLOCKED] = True
            request.session.set_expiry(REMEMBER_FOR)
            Card.objects.filter(pk=card.pk).update(times_opened=F("times_opened") + 1)
            return _private(redirect("card:card"))
        else:
            cache.set(key, tries + 1, 60 * 60)
            error = "That's not it. Check your card and try again."

    if not _unlocked(request):
        return _private(render(request, "card/gate.html", {"error": error},
                               status=403 if error else 200))

    return _private(render(request, "card/card.html", {
        "story": _story(),
        "form": NoteForm(),
        "sent": request.session.pop("card_note_sent", False),
    }))


@require_POST
def note(request):
    _open_card()
    if not _unlocked(request):
        return _private(redirect("card:card"))
    form = NoteForm(request.POST)
    if form.is_valid():
        if not form.cleaned_data["website"]:
            Note.objects.create(name=form.cleaned_data["name"].strip(),
                                message=form.cleaned_data["message"].strip())
        request.session["card_note_sent"] = True
        return _private(redirect(reverse("card:card") + "#note"))
    return _private(render(request, "card/card.html", {
        "story": _story(), "form": form, "sent": False}, status=400))


def _file_chunks(handle, remaining):
    try:
        while remaining > 0:
            data = handle.read(min(CHUNK, remaining))
            if not data:
                break
            remaining -= len(data)
            yield data
    finally:
        handle.close()


@require_http_methods(["GET", "HEAD"])
def card_file(request, name):
    """Serve the video or cover, with byte ranges so iPhones can play and skip."""
    _open_card()
    if not _unlocked(request) or name not in FILES:
        raise Http404
    path = settings.CARD_DIR / name
    if not path.is_file():
        raise Http404
    size = path.stat().st_size
    content_type = FILES[name]

    match = RANGE.match(request.headers.get("Range", "").strip())
    if match and (match[1] or match[2]):
        if match[1]:
            start = int(match[1])
            end = min(int(match[2]), size - 1) if match[2] else size - 1
        else:                                   # "bytes=-500": the last 500 bytes
            start, end = max(0, size - int(match[2])), size - 1
        if start > end or start >= size:
            response = HttpResponse(status=416)
            response["Content-Range"] = f"bytes */{size}"
            return _private(response)
        handle = path.open("rb")
        handle.seek(start)
        length = end - start + 1
        response = StreamingHttpResponse(_file_chunks(handle, length), status=206,
                                         content_type=content_type)
        response["Content-Range"] = f"bytes {start}-{end}/{size}"
        response["Content-Length"] = str(length)
    else:
        response = FileResponse(path.open("rb"), content_type=content_type)

    response["Accept-Ranges"] = "bytes"
    response["Cache-Control"] = "private, max-age=86400"
    return _private(response)
