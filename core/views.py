from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.exceptions import PermissionDenied
from django.db import IntegrityError
from django.db.models.deletion import ProtectedError
from django.db.models import Avg, Count, Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import CategoryForm, LessonRequestForm, OfferForm, ProfileForm, RegisterForm, ReviewForm
from .models import Category, Favorite, LessonRequest, Offer, Review, User


def offer_queryset():
    return Offer.objects.select_related("author", "category").annotate(
        average=Avg("reviews__rating"),
        rating_total=Count("reviews", distinct=True),
        completed_total=Count("lesson_requests", filter=Q(lesson_requests__status=LessonRequest.Status.COMPLETED), distinct=True),
    )


def filter_offers(request, queryset):
    search = request.GET.get("q", "").strip()
    category = request.GET.get("category", "")
    level = request.GET.get("level", "")
    lesson_format = request.GET.get("format", "")
    rating = request.GET.get("rating", "")
    if search:
        queryset = queryset.filter(title__icontains=search)
    if category:
        queryset = queryset.filter(category__slug=category)
    if level in Offer.Level.values:
        queryset = queryset.filter(level=level)
    if lesson_format in Offer.Format.values:
        queryset = queryset.filter(lesson_format=lesson_format)
    try:
        minimum_rating = int(rating)
        if 1 <= minimum_rating <= 5:
            queryset = queryset.filter(average__gte=minimum_rating)
    except (TypeError, ValueError):
        pass
    return queryset


def explore(request):
    offers = filter_offers(request, offer_queryset().filter(status=Offer.Status.PUBLISHED))
    return render(request, "core/offer_list.html", {"offers": offers, "page_title": "Explore", "categories": Category.objects.all()})


def popular(request):
    offers = filter_offers(request, offer_queryset().filter(status=Offer.Status.PUBLISHED, average__gte=4))
    return render(request, "core/offer_list.html", {"offers": offers, "page_title": "Popular offers", "categories": Category.objects.all()})


def categories(request):
    items = Category.objects.annotate(published_count=Count("offers", filter=Q(offers__status=Offer.Status.PUBLISHED))).order_by("name")
    return render(request, "core/categories.html", {"categories": items})


def category_offers(request, slug):
    category = get_object_or_404(Category, slug=slug)
    offers = filter_offers(request, offer_queryset().filter(status=Offer.Status.PUBLISHED, category=category))
    return render(request, "core/offer_list.html", {"offers": offers, "page_title": category.name, "categories": Category.objects.all()})


def mentors(request):
    users = User.objects.filter(offers__status=Offer.Status.PUBLISHED, is_banned=False).annotate(
        offer_total=Count("offers", filter=Q(offers__status=Offer.Status.PUBLISHED), distinct=True),
        average=Avg("offers__reviews__rating"),
        completed_total=Count("offers__lesson_requests", filter=Q(offers__lesson_requests__status=LessonRequest.Status.COMPLETED), distinct=True),
    ).distinct()
    return render(request, "core/mentors.html", {"mentors": users})


def register(request):
    if request.user.is_authenticated:
        return redirect("explore")
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "Your account has been created.")
        return redirect("profile", username=user.username)
    return render(request, "registration/register.html", {"form": form})


def profile(request, username):
    profile_user = get_object_or_404(User, username=username)
    offers = offer_queryset().filter(author=profile_user, status=Offer.Status.PUBLISHED)
    reviews = Review.objects.filter(offer__author=profile_user).select_related("author", "offer")
    context = {
        "profile_user": profile_user,
        "offers": offers,
        "reviews": reviews,
        "average_rating": profile_user.average_rating(),
        "completed_count": profile_user.completed_lessons_count(),
    }
    return render(request, "core/profile.html", context)


@login_required
def profile_edit(request):
    form = ProfileForm(request.POST or None, request.FILES or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        messages.success(request, "Profile updated.")
        return redirect("profile", username=user.username)
    return render(request, "core/form.html", {"form": form, "page_title": "Edit profile", "submit_text": "Save"})


def offer_detail(request, pk):
    offer = get_object_or_404(offer_queryset().prefetch_related("reviews__author"), pk=pk)
    can_view_private = request.user.is_authenticated and (request.user == offer.author or request.user.is_staff)
    if offer.status != Offer.Status.PUBLISHED and not can_view_private:
        raise Http404
    is_favorite = request.user.is_authenticated and Favorite.objects.filter(user=request.user, offer=offer).exists()
    has_active_request = request.user.is_authenticated and LessonRequest.objects.filter(
        requester=request.user, offer=offer, status__in=[LessonRequest.Status.PENDING, LessonRequest.Status.ACCEPTED]
    ).exists()
    return render(request, "core/offer_detail.html", {"offer": offer, "is_favorite": is_favorite, "has_active_request": has_active_request})


@login_required
def offer_create(request):
    if request.user.is_banned:
        messages.error(request, "Banned users cannot create offers.")
        return redirect("explore")
    form = OfferForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        offer = form.save(commit=False)
        offer.author = request.user
        offer.status = Offer.Status.DRAFT if "save_draft" in request.POST else Offer.Status.PENDING
        offer.save()
        messages.success(request, "Draft saved." if offer.status == Offer.Status.DRAFT else "Offer sent for moderation.")
        return redirect("offer_detail", pk=offer.pk)
    return render(request, "core/offer_form.html", {"form": form, "page_title": "Create offer"})


@login_required
def offer_edit(request, pk):
    offer = get_object_or_404(Offer, pk=pk)
    if request.user != offer.author and not request.user.is_staff:
        raise PermissionDenied
    form = OfferForm(request.POST or None, request.FILES or None, instance=offer)
    if request.method == "POST" and form.is_valid():
        offer = form.save(commit=False)
        if not request.user.is_staff:
            offer.status = Offer.Status.DRAFT if "save_draft" in request.POST else Offer.Status.PENDING
        offer.save()
        if request.user.is_staff:
            messages.success(request, "Offer updated.")
        elif offer.status == Offer.Status.DRAFT:
            messages.success(request, "Draft saved.")
        else:
            messages.success(request, "Changes saved and sent for moderation.")
        return redirect("offer_detail", pk=offer.pk)
    return render(request, "core/offer_form.html", {"form": form, "page_title": "Edit offer", "offer": offer})


@login_required
@require_POST
def offer_delete(request, pk):
    offer = get_object_or_404(Offer, pk=pk)
    if request.user != offer.author and not request.user.is_staff:
        raise PermissionDenied
    offer.delete()
    messages.success(request, "Offer deleted.")
    return redirect("my_offers" if not request.user.is_staff else "explore")


@login_required
def my_offers(request):
    offers = offer_queryset().filter(author=request.user)
    return render(request, "core/offer_list.html", {"offers": offers, "page_title": "My offers", "categories": Category.objects.all(), "hide_filters": True})


@login_required
@require_POST
def toggle_favorite(request, pk):
    offer = get_object_or_404(Offer, pk=pk, status=Offer.Status.PUBLISHED)
    favorite, created = Favorite.objects.get_or_create(user=request.user, offer=offer)
    if not created:
        favorite.delete()
        messages.info(request, "Removed from favorites.")
    else:
        messages.success(request, "Added to favorites.")
    return redirect(request.POST.get("next") or offer.get_absolute_url())


@login_required
def favorites(request):
    offers = offer_queryset().filter(status=Offer.Status.PUBLISHED, favorited_by__user=request.user)
    return render(request, "core/offer_list.html", {"offers": offers, "page_title": "Favorites", "categories": Category.objects.all(), "hide_filters": True})


@login_required
def request_create(request, pk):
    offer = get_object_or_404(Offer, pk=pk, status=Offer.Status.PUBLISHED)
    if request.user.is_banned:
        messages.error(request, "Banned users cannot send lesson requests.")
        return redirect("offer_detail", pk=pk)
    if request.user == offer.author:
        messages.error(request, "You cannot request your own offer.")
        return redirect("offer_detail", pk=pk)
    if LessonRequest.objects.filter(offer=offer, requester=request.user, status__in=[LessonRequest.Status.PENDING, LessonRequest.Status.ACCEPTED]).exists():
        messages.error(request, "You already have an active request for this offer.")
        return redirect("offer_detail", pk=pk)
    form = LessonRequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        lesson_request = form.save(commit=False)
        lesson_request.offer = offer
        lesson_request.requester = request.user
        try:
            lesson_request.save()
        except IntegrityError:
            messages.error(request, "You already have an active request for this offer.")
        else:
            messages.success(request, "Lesson request sent.")
        return redirect("my_requests")
    return render(request, "core/form.html", {"form": form, "page_title": f"Request: {offer.title}", "submit_text": "Send request"})


@login_required
def my_requests(request):
    sent = LessonRequest.objects.filter(requester=request.user).select_related("offer", "offer__author")
    received = LessonRequest.objects.filter(offer__author=request.user).select_related("offer", "requester").prefetch_related("review")
    return render(request, "core/requests.html", {"sent_requests": sent, "received_requests": received})


@login_required
@require_POST
def request_status(request, pk, action):
    lesson_request = get_object_or_404(LessonRequest.objects.select_related("offer"), pk=pk)
    owner_actions = {
        "accept": (LessonRequest.Status.PENDING, LessonRequest.Status.ACCEPTED),
        "reject": (LessonRequest.Status.PENDING, LessonRequest.Status.REJECTED),
        "complete": (LessonRequest.Status.ACCEPTED, LessonRequest.Status.COMPLETED),
    }
    if action in owner_actions:
        if lesson_request.offer.author != request.user:
            raise PermissionDenied
        current, new = owner_actions[action]
    elif action == "cancel":
        if lesson_request.requester != request.user:
            raise PermissionDenied
        current, new = (lesson_request.status, LessonRequest.Status.CANCELLED)
        if current not in [LessonRequest.Status.PENDING, LessonRequest.Status.ACCEPTED]:
            messages.error(request, "This request can no longer be cancelled.")
            return redirect("my_requests")
    else:
        raise Http404
    if lesson_request.status != current:
        messages.error(request, "This status change is not allowed.")
    else:
        lesson_request.status = new
        lesson_request.save(update_fields=["status", "updated_at"])
        messages.success(request, f"Request marked as {lesson_request.get_status_display().lower()}.")
    return redirect("my_requests")


@login_required
def review_manage(request, request_pk):
    lesson_request = get_object_or_404(LessonRequest.objects.select_related("offer"), pk=request_pk, requester=request.user, status=LessonRequest.Status.COMPLETED)
    review = Review.objects.filter(lesson_request=lesson_request).first()
    form = ReviewForm(request.POST or None, instance=review)
    if request.method == "POST" and form.is_valid():
        review = form.save(commit=False)
        review.lesson_request = lesson_request
        review.offer = lesson_request.offer
        review.author = request.user
        review.full_clean()
        review.save()
        messages.success(request, "Review saved.")
        return redirect("offer_detail", pk=lesson_request.offer_id)
    return render(request, "core/form.html", {"form": form, "page_title": "Your review", "submit_text": "Save review"})


@login_required
@require_POST
def review_delete(request, pk):
    review = get_object_or_404(Review, pk=pk)
    if review.author != request.user and not request.user.is_staff:
        raise PermissionDenied
    offer_id = review.offer_id
    review.delete()
    messages.success(request, "Review deleted.")
    return redirect("offer_detail", pk=offer_id)


@user_passes_test(lambda user: user.is_staff)
def moderation(request):
    offers = offer_queryset().filter(status=Offer.Status.PENDING)
    return render(request, "core/moderation.html", {"offers": offers})


@user_passes_test(lambda user: user.is_staff)
@require_POST
def moderate_offer(request, pk, action):
    offer = get_object_or_404(Offer, pk=pk, status=Offer.Status.PENDING)
    if action == "publish":
        offer.status = Offer.Status.PUBLISHED
    elif action == "reject":
        offer.status = Offer.Status.REJECTED
    else:
        raise Http404
    offer.save(update_fields=["status", "updated_at"])
    messages.success(request, f"Offer marked as {offer.get_status_display().lower()}.")
    return redirect("moderation")


@user_passes_test(lambda user: user.is_staff)
def user_management(request):
    users = User.objects.order_by("username")
    return render(request, "core/user_management.html", {"users": users})


@user_passes_test(lambda user: user.is_staff)
@require_POST
def toggle_ban(request, pk):
    user = get_object_or_404(User, pk=pk)
    if user == request.user or (user.is_superuser and not request.user.is_superuser):
        raise PermissionDenied
    user.is_banned = not user.is_banned
    user.save(update_fields=["is_banned"])
    messages.success(request, f"{user.username} is now {'banned' if user.is_banned else 'unbanned'}.")
    return redirect("user_management")


@user_passes_test(lambda user: user.is_superuser)
@require_POST
def toggle_admin(request, pk):
    user = get_object_or_404(User, pk=pk)
    if user == request.user or user.is_superuser:
        raise PermissionDenied
    user.is_staff = not user.is_staff
    user.save(update_fields=["is_staff"])
    messages.success(request, f"Administrator access {'granted to' if user.is_staff else 'removed from'} {user.username}.")
    return redirect("user_management")


@user_passes_test(lambda user: user.is_superuser)
def category_manage(request, pk=None):
    category = get_object_or_404(Category, pk=pk) if pk else None
    form = CategoryForm(request.POST or None, instance=category)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Category saved.")
        return redirect("category_manage")
    return render(request, "core/category_manage.html", {"form": form, "categories": Category.objects.all(), "editing": category})


@user_passes_test(lambda user: user.is_superuser)
@require_POST
def category_delete(request, pk):
    category = get_object_or_404(Category, pk=pk)
    try:
        category.delete()
    except ProtectedError:
        messages.error(request, "A category with offers cannot be deleted.")
    else:
        messages.success(request, "Category deleted.")
    return redirect("category_manage")
