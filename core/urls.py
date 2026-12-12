from django.urls import path

from . import views


urlpatterns = [
    path("", views.explore, name="explore"),
    path("popular/", views.popular, name="popular"),
    path("categories/", views.categories, name="categories"),
    path("categories/<slug:slug>/", views.category_offers, name="category_offers"),
    path("mentors/", views.mentors, name="mentors"),
    path("register/", views.register, name="register"),
    path("profile/edit/", views.profile_edit, name="profile_edit"),
    path("profile/<str:username>/", views.profile, name="profile"),
    path("offers/create/", views.offer_create, name="offer_create"),
    path("offers/mine/", views.my_offers, name="my_offers"),
    path("offers/<int:pk>/", views.offer_detail, name="offer_detail"),
    path("offers/<int:pk>/edit/", views.offer_edit, name="offer_edit"),
    path("offers/<int:pk>/delete/", views.offer_delete, name="offer_delete"),
    path("offers/<int:pk>/favorite/", views.toggle_favorite, name="toggle_favorite"),
    path("offers/<int:pk>/request/", views.request_create, name="request_create"),
    path("favorites/", views.favorites, name="favorites"),
    path("requests/", views.my_requests, name="my_requests"),
    path("requests/<int:pk>/<str:action>/", views.request_status, name="request_status"),
    path("requests/<int:request_pk>/review/", views.review_manage, name="review_manage"),
    path("reviews/<int:pk>/delete/", views.review_delete, name="review_delete"),
    path("management/moderation/", views.moderation, name="moderation"),
    path("management/moderation/<int:pk>/<str:action>/", views.moderate_offer, name="moderate_offer"),
    path("management/users/", views.user_management, name="user_management"),
    path("management/users/<int:pk>/ban/", views.toggle_ban, name="toggle_ban"),
    path("management/users/<int:pk>/admin/", views.toggle_admin, name="toggle_admin"),
    path("management/categories/", views.category_manage, name="category_manage"),
    path("management/categories/<int:pk>/edit/", views.category_manage, name="category_edit"),
    path("management/categories/<int:pk>/delete/", views.category_delete, name="category_delete"),
]
