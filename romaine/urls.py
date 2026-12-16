from django.urls import path

from . import views

app_name = "romaine"

urlpatterns = [
    path("", views.rank, name="rank"),
    path("move/", views.rank_move, name="rank_move"),
    path("order/", views.rank_order, name="rank_order"),
    path("reset/", views.rank_reset, name="rank_reset"),
    path("how-you-eat/", views.diet, name="diet"),
    path("places/", views.places, name="places"),
    path("places/<slug:slug>/", views.place_tips, name="place_tips"),
    path("places/<slug:slug>/pick/", views.tip_toggle, name="tip_toggle"),
]
