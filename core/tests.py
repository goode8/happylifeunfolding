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
