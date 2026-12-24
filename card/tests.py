import shutil
import tempfile
from pathlib import Path

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import include, path

from .models import Card, Note

# The real address comes from .env; tests use their own.
urlpatterns = [path("card-test/", include("card.urls"))]

VIDEO = bytes(range(256)) * 4          # 1,024 bytes standing in for the video


class CardTestBase(TestCase):
    def setUp(self):
        cache.clear()
        self.dir = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.dir)
        (self.dir / "video.mp4").write_bytes(VIDEO)
        (self.dir / "cover.png").write_bytes(b"\x89PNG fake")
        (self.dir / "book.pdf").write_bytes(b"%PDF-1.4 fake")
        patcher = override_settings(ROOT_URLCONF=__name__, CARD_PASSWORD="snowman",
                                    CARD_DIR=self.dir)
        patcher.enable()
        self.addCleanup(patcher.disable)

    def unlock(self):
        return self.client.post("/card-test/", {"password": "snowman"})


class GateTests(CardTestBase):
    def test_gate_says_hello_and_hides_everything(self):
        r = self.client.get("/card-test/")
        self.assertNotContains(r, "<h1>")          # the greeting is only on the card
        self.assertNotContains(r, "video.mp4")
        self.assertEqual(r["X-Robots-Tag"], "noindex, nofollow, noarchive")
        self.assertContains(r, 'name="robots" content="noindex')

    def test_wrong_password(self):
        r = self.client.post("/card-test/", {"password": "nope"})
        self.assertEqual(r.status_code, 403)
        self.assertContains(r, "not it", status_code=403)
        self.assertEqual(self.client.get("/card-test/file/video.mp4").status_code, 404)

    def test_right_password_forgives_caps_and_spaces(self):
        r = self.client.post("/card-test/", {"password": " Snow Man "})
        self.assertRedirects(r, "/card-test/")
        self.assertEqual(Card.load().times_opened, 1)
        page = self.client.get("/card-test/")
        self.assertContains(page, "/card-test/file/video.mp4")
        self.assertContains(page, "<h1>Hey, Neighbor!</h1>", html=True)
        self.assertContains(page, "Salamander Grand Piano")       # music credit (CC BY 3.0)
        self.assertContains(page, "Read the story")

    def test_too_many_tries_locks_out(self):
        for _ in range(10):
            self.client.post("/card-test/", {"password": "nope"})
        r = self.unlock()
        self.assertEqual(r.status_code, 403)
        self.assertContains(r, "Too many tries", status_code=403)

    def test_switched_off_is_404(self):
        self.unlock()
        Card.objects.filter(pk=1).update(is_open=False)
        self.assertEqual(self.client.get("/card-test/").status_code, 404)
        self.assertEqual(self.client.get("/card-test/file/video.mp4").status_code, 404)

    def test_no_password_set_is_404(self):
        with override_settings(CARD_PASSWORD=""):
            self.assertEqual(self.client.get("/card-test/").status_code, 404)
            self.assertEqual(self.client.post("/card-test/", {"password": ""}).status_code, 404)


class FileTests(CardTestBase):
    def setUp(self):
        super().setUp()
        self.unlock()

    def body(self, r):
        return b"".join(r.streaming_content)

    def test_whole_file(self):
        r = self.client.get("/card-test/file/video.mp4")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r["Content-Type"], "video/mp4")
        self.assertEqual(r["Accept-Ranges"], "bytes")
        self.assertEqual(self.body(r), VIDEO)

    def test_range_for_iphones(self):
        r = self.client.get("/card-test/file/video.mp4", HTTP_RANGE="bytes=0-1")
        self.assertEqual(r.status_code, 206)
        self.assertEqual(r["Content-Range"], "bytes 0-1/1024")
        self.assertEqual(self.body(r), VIDEO[:2])

        r = self.client.get("/card-test/file/video.mp4", HTTP_RANGE="bytes=1000-")
        self.assertEqual(self.body(r), VIDEO[1000:])
        r = self.client.get("/card-test/file/video.mp4", HTTP_RANGE="bytes=-24")
        self.assertEqual(r["Content-Range"], "bytes 1000-1023/1024")
        r = self.client.get("/card-test/file/video.mp4", HTTP_RANGE="bytes=500-99999")
        self.assertEqual(r["Content-Range"], "bytes 500-1023/1024")

    def test_range_past_the_end(self):
        r = self.client.get("/card-test/file/video.mp4", HTTP_RANGE="bytes=5000-")
        self.assertEqual(r.status_code, 416)
        self.assertEqual(r["Content-Range"], "bytes */1024")

    def test_only_card_files(self):
        self.assertEqual(self.client.get("/card-test/file/notes.txt").status_code, 404)
        self.assertEqual(self.client.get("/card-test/file/..%2Fx").status_code, 404)

    def test_cover(self):
        r = self.client.get("/card-test/file/cover.png")
        self.assertEqual(r["Content-Type"], "image/png")


class NoteTests(CardTestBase):
    def test_note_needs_password(self):
        self.client.post("/card-test/note/", {"name": "Bot", "message": "hi"})
        self.assertFalse(Note.objects.exists())

    def test_send_a_note(self):
        self.unlock()
        r = self.client.post("/card-test/note/", {"name": "Char", "message": "Walk at 4?"})
        self.assertRedirects(r, "/card-test/#note", fetch_redirect_response=False)
        note = Note.objects.get()
        self.assertEqual((note.name, note.message), ("Char", "Walk at 4?"))
        self.assertContains(self.client.get("/card-test/"), "Thank you!")

    def test_bots_that_fill_the_hidden_box_are_dropped(self):
        self.unlock()
        self.client.post("/card-test/note/",
                         {"name": "x", "message": "buy", "website": "spam.example"})
        self.assertFalse(Note.objects.exists())

    def test_empty_note_shows_error(self):
        self.unlock()
        r = self.client.post("/card-test/note/", {"name": "", "message": ""})
        self.assertEqual(r.status_code, 400)
        self.assertContains(r, "Please add your name", status_code=400)


class CsrfTests(CardTestBase):
    def test_password_form_passes_csrf_like_a_real_browser(self):
        """A no-referrer policy makes browsers send "Origin: null", which CSRF rejects."""
        r = self.client.get("/card-test/")
        self.assertNotContains(r, 'content="no-referrer"')
        browser = self.client_class(enforce_csrf_checks=True)
        browser.get("/card-test/")
        token = browser.cookies["csrftoken"].value
        r = browser.post("/card-test/", {"password": "snowman", "csrfmiddlewaretoken": token},
                         HTTP_ORIGIN="http://testserver")
        self.assertEqual(r.status_code, 302)


class BookTests(CardTestBase):
    def test_book_link_and_pdf(self):
        self.assertNotContains(self.client.get("/card-test/"), "book.pdf")   # not before the password
        self.assertEqual(self.client.get("/card-test/file/book.pdf").status_code, 404)
        self.unlock()
        self.assertContains(self.client.get("/card-test/"), "Read the story")
        r = self.client.get("/card-test/file/book.pdf")
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertEqual(r["Content-Disposition"],
                         'inline; filename="Once Upon a Time on Live Oak Way.pdf"')

    def test_no_book_no_link(self):
        (self.dir / "book.pdf").unlink()
        self.unlock()
        self.assertNotContains(self.client.get("/card-test/"), "Read the story")
