from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Avg
from django.urls import reverse


class User(AbstractUser):
    avatar = models.ImageField(upload_to="avatars/", blank=True)
    bio = models.TextField(max_length=500, blank=True)
    is_banned = models.BooleanField(default=False)

    def average_rating(self):
        value = Review.objects.filter(offer__author=self).aggregate(value=Avg("rating"))["value"]
        return round(value or 0, 1)

    def published_offers_count(self):
        return self.offers.filter(status=Offer.Status.PUBLISHED).count()

    def completed_lessons_count(self):
        return LessonRequest.objects.filter(offer__author=self, status=LessonRequest.Status.COMPLETED).count()


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=110, unique=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("category_offers", args=[self.slug])


class Offer(models.Model):
    class Level(models.TextChoices):
        BEGINNER = "beginner", "Beginner"
        INTERMEDIATE = "intermediate", "Intermediate"
        ADVANCED = "advanced", "Advanced"

    class Format(models.TextChoices):
        ONLINE = "online", "Online"
        OFFLINE = "offline", "Offline"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PENDING = "pending", "Pending"
        PUBLISHED = "published", "Published"
        REJECTED = "rejected", "Rejected"

    title = models.CharField(max_length=150)
    description = models.TextField()
    image = models.ImageField(upload_to="offers/")
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="offers")
    level = models.CharField(max_length=20, choices=Level.choices)
    lesson_format = models.CharField(max_length=10, choices=Format.choices)
    duration_minutes = models.PositiveIntegerField(validators=[MinValueValidator(15), MaxValueValidator(480)])
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name="offers")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("offer_detail", args=[self.pk])

    def average_rating(self):
        value = self.reviews.aggregate(value=Avg("rating"))["value"]
        return round(value or 0, 1)

    def ratings_count(self):
        return self.reviews.count()

    def completed_lessons_count(self):
        return self.lesson_requests.filter(status=LessonRequest.Status.COMPLETED).count()


class LessonRequest(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"
        REJECTED = "rejected", "Rejected"
        COMPLETED = "completed", "Completed"
        CANCELLED = "cancelled", "Cancelled"

    offer = models.ForeignKey(Offer, on_delete=models.CASCADE, related_name="lesson_requests")
    requester = models.ForeignKey(User, on_delete=models.CASCADE, related_name="sent_requests")
    message = models.TextField(max_length=500, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["offer", "requester"],
                condition=models.Q(status__in=["pending", "accepted"]),
                name="unique_active_lesson_request",
            )
        ]

    def __str__(self):
        return f"{self.requester} - {self.offer}"

    def clean(self):
        if self.offer_id and self.requester_id and self.offer.author_id == self.requester_id:
            raise ValidationError("You cannot request your own offer.")


class Review(models.Model):
    lesson_request = models.OneToOneField(LessonRequest, on_delete=models.CASCADE, related_name="review")
    offer = models.ForeignKey(Offer, on_delete=models.CASCADE, related_name="reviews")
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name="reviews_written")
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    text = models.TextField(max_length=1000)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.rating}/5 for {self.offer}"

    def clean(self):
        if not self.lesson_request_id:
            return
        if self.lesson_request.status != LessonRequest.Status.COMPLETED:
            raise ValidationError("A review can only be added after a completed lesson.")
        if self.lesson_request.requester_id != self.author_id:
            raise ValidationError("Only the lesson requester can leave this review.")
        if self.lesson_request.offer_id != self.offer_id:
            raise ValidationError("The review offer does not match the lesson request.")


class Favorite(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="favorites")
    offer = models.ForeignKey(Offer, on_delete=models.CASCADE, related_name="favorited_by")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["user", "offer"], name="unique_favorite")]

    def __str__(self):
        return f"{self.user} - {self.offer}"
