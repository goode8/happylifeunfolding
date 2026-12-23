import os
from django.conf import settings
from django.contrib import admin
from django.urls import path, include
from django.http import HttpResponse
from django.contrib.sitemaps.views import sitemap
from core.views import apple_app_site_association
from core.sitemaps import StaticViewSitemap, AppSitemap

sitemaps = {
    'static': StaticViewSitemap,
    'apps': AppSitemap,
}

SECRET_ADMIN_URL_PATH = os.environ.get('SECRET_ADMIN_URL_PATH', 'default-fallback')


def robots_txt(request):
    lines = [
        "# Allow major search engines",
        "User-agent: Googlebot",
        "User-agent: Bingbot",
        "User-agent: Slurp",
        "User-agent: DuckDuckBot",
        "Allow: /",
        "",
        "# Allow social media crawlers",
        "User-agent: facebookexternalhit",
        "User-agent: Twitterbot",
        "User-agent: LinkedInBot",
        "Allow: /",
        "",
        "# Allow OpenAI SearchBot",
        "User-agent: OAI-SearchBot",
        "Allow: /",
        "",
        "# Block SEO crawlers",
        "User-agent: SemrushBot",
        "User-agent: AhrefsBot",
        "User-agent: MJ12bot",
        "User-agent: DotBot",
        "Disallow: /",
        "",
        "# Block everything else",
        "User-agent: *",
        "Disallow: /",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain")


urlpatterns = [
    path('robots.txt', robots_txt),
    path('sitemap.xml', sitemap, {'sitemaps': sitemaps}, name='django.contrib.sitemaps.views.sitemap'),

    # Apple Universal Links — must be served at domain root, no redirects
    path('.well-known/apple-app-site-association', apple_app_site_association, name='aasa'),

    path("accounts/", include("django.contrib.auth.urls")),
    path("tiatrex/", include("tia_core.urls")),
    path("eat/", include("romaine.urls")),   # Romaine Calm
    path("", include("core.urls")),
    path(f"{SECRET_ADMIN_URL_PATH}/", admin.site.urls),
]

# Holiday card, at a secret address set in .env (CARD_URL_PATH).
if settings.CARD_URL_PATH:
    urlpatterns.insert(0, path(f"{settings.CARD_URL_PATH}/", include("card.urls")))
