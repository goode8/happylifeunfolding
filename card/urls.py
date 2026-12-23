from django.urls import path

from . import views

app_name = "card"

urlpatterns = [
    path("", views.card, name="card"),
    path("note/", views.note, name="note"),
    path("file/<str:name>", views.card_file, name="file"),
]
