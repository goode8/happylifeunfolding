import shutil
import tempfile

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase, override_settings

from .models import App


class MissingLogoTests(TestCase):
    """Publishing an app without core/static/core/images/<slug>.png used to
    crash the home page and the apps list (500). Now the emoji shows instead."""

    @classmethod
    def setUpClass(cls):
        # Build the static manifest the way the live site does (collectstatic),
        # so {% static %} behaves exactly like production.
        cls.static_root = tempfile.mkdtemp()
        cls.settings = override_settings(STATIC_ROOT=cls.static_root)
        cls.settings.enable()                    # Django resets static storage itself
        call_command("collectstatic", interactive=False, verbosity=0)
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        cls.settings.disable()
        shutil.rmtree(cls.static_root, ignore_errors=True)

    def make_app(self, slug, emoji="🧪"):
        return App.objects.create(name=slug.title(), slug=slug, tagline="t", description="d",
                                  category="other", emoji=emoji, is_published=True)

    def test_new_app_without_logo_does_not_crash(self):
        self.make_app("brand-new", emoji="🎁")
        for url in ["/", "/apps/", "/apps/brand-new/", "/apps/brand-new/support/",
                    "/apps/brand-new/privacy/"]:
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
        self.assertContains(self.client.get("/"), "🎁")

    def test_app_with_logo_still_shows_it(self):
        app = self.make_app("romaine-calm")
        self.assertIn("core/images/romaine-calm.", app.icon_url)
        self.assertContains(self.client.get("/apps/"), app.icon_url)

    def test_missing_logo_has_no_url(self):
        self.assertEqual(self.make_app("brand-new").icon_url, "")

    def test_admin_says_whether_the_logo_was_found(self):
        User.objects.create_superuser("boss", "boss@example.com", "pw")
        self.client.login(username="boss", password="pw")
        from django.urls import reverse
        missing = self.make_app("brand-new")
        found = self.make_app("romaine-calm")
        r = self.client.get(reverse("admin:core_app_change", args=[missing.pk]))
        self.assertContains(r, "No logo found")
        r = self.client.get(reverse("admin:core_app_change", args=[found.pk]))
        self.assertContains(r, "Found <code>core/images/romaine-calm.png</code>")


class TiaMenuTests(TestCase):
    """Tia T-Rex has no bottom menu: everything is on the Play page, and every
    other page has its own way back to it."""

    from pathlib import Path
    DIR = Path(__file__).resolve().parent.parent / "tia_core" / "templates" / "tia_core"

    def read(self, name):
        return (self.DIR / name).read_text()

    def test_no_page_has_the_old_bottom_menu(self):
        for page in self.DIR.glob("*.html"):
            self.assertNotIn("<nav", page.read_text(), page.name)

    def test_every_page_can_get_home(self):
        for page in self.DIR.glob("*.html"):
            if page.name != "play.html":
                text = page.read_text()
                self.assertTrue("url 'play'" in text or "PLAY_URL" in text, page.name)

    def test_play_page_has_lookup_first_under_explore_and_credits_last(self):
        text = self.read("play.html")
        explore = text.index("Explore and Learn\n      </h2>")
        order = [text.index(s) for s in ("Animal Lookup", "Pangaea to Now",
                                          "Extinction Events", "Before Mammals",
                                          "url 'credits'")]
        self.assertLess(explore, order[0])
        self.assertEqual(order, sorted(order))
        self.assertIn("Search any animal in the game", text)
        self.assertIn("🔍", text)

    def test_lineage_uses_quick_time_machine_not_slow_flipbook(self):
        text = self.read("game.html")
        self.assertIn("function runTimeMachine", text)
        self.assertNotIn("runFlipbook", text)
        self.assertIn("Tap to skip", text)
        # The Next bar must exist before the script that hides it runs
        self.assertLess(text.index('id="next-bar"'), text.index("const rounds"))

    def test_play_page_footer_has_kofi_and_brewing_but_not_buy_me_a_coffee(self):
        text = self.read("play.html")
        self.assertIn("https://ko-fi.com/happylifeunfolding", text)
        self.assertIn('href="https://www.happylifeunfolding.com"', text)   # "what else is brewing" link
        self.assertNotIn("buymeacoffee", text)


class NoBuyMeACoffeeTests(TestCase):
    """The Buy Me a Coffee account can't be logged into, so the button is gone; Ko-fi stays."""

    def test_footer_and_about_page(self):
        from pathlib import Path
        folder = Path(__file__).resolve().parent / "templates" / "core"
        for name in ["base.html", "about.html"]:
            text = (folder / name).read_text()
            self.assertNotIn("buymeacoffee", text, name)
            self.assertIn("ko-fi.com/happylifeunfolding", text, name)


class ThemeColorTests(TestCase):
    """Django admin saves theme="auto" in the same browser storage. The site used to
    read it, match no color rules, and show a page with no colors until you toggled."""

    def read(self, *parts):
        from pathlib import Path
        return Path(__file__).resolve().parent.joinpath(*parts).read_text()

    def test_dark_colors_are_the_fallback(self):
        self.assertIn(':root,\n[data-theme="dark"] {', self.read("static", "core", "css", "main.css"))

    def test_site_uses_its_own_key_and_ignores_auto(self):
        js = self.read("static", "core", "js", "main.js")
        self.assertIn("const THEME_KEY = 'hlu-theme';", js)
        self.assertIn("(t === 'light' || t === 'dark') ? t : 'dark'", js)
        self.assertNotIn("localStorage.setItem('theme'", js)
