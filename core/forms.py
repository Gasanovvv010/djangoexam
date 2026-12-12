from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.utils.text import slugify

from .models import Category, LessonRequest, Offer, Review, User


class RegisterForm(UserCreationForm):
    email = forms.EmailField(required=True)

    class Meta:
        model = User
        fields = ("username", "email", "password1", "password2")

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("This email is already registered.")
        return email


class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("username", "email", "avatar", "bio")
        widgets = {"bio": forms.Textarea(attrs={"rows": 4})}

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError("This email is already in use.")
        return email


class OfferForm(forms.ModelForm):
    class Meta:
        model = Offer
        fields = ("title", "description", "image", "category", "level", "lesson_format", "duration_minutes")
        widgets = {
            "description": forms.Textarea(attrs={"rows": 6}),
            "duration_minutes": forms.NumberInput(attrs={"min": 15, "max": 480}),
        }

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        if len(title) < 5:
            raise forms.ValidationError("The title must contain at least 5 characters.")
        return title

    def clean_description(self):
        description = self.cleaned_data["description"].strip()
        if len(description) < 20:
            raise forms.ValidationError("The description must contain at least 20 characters.")
        return description


class LessonRequestForm(forms.ModelForm):
    class Meta:
        model = LessonRequest
        fields = ("message",)
        widgets = {"message": forms.Textarea(attrs={"rows": 4, "placeholder": "Tell the mentor what you want to learn"})}


class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ("rating", "text")
        widgets = {
            "rating": forms.Select(choices=[(number, f"{number} star" if number == 1 else f"{number} stars") for number in range(1, 6)]),
            "text": forms.Textarea(attrs={"rows": 4}),
        }

    def clean_text(self):
        text = self.cleaned_data["text"].strip()
        if len(text) < 5:
            raise forms.ValidationError("The review must contain at least 5 characters.")
        return text


class CategoryForm(forms.ModelForm):
    class Meta:
        model = Category
        fields = ("name",)

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        existing = Category.objects.filter(name__iexact=name)
        if self.instance.pk:
            existing = existing.exclude(pk=self.instance.pk)
        if existing.exists():
            raise forms.ValidationError("This category already exists.")
        return name

    def save(self, commit=True):
        category = super().save(commit=False)
        base_slug = slugify(category.name) or "category"
        slug = base_slug
        number = 2
        while Category.objects.filter(slug=slug).exclude(pk=category.pk).exists():
            slug = f"{base_slug}-{number}"
            number += 1
        category.slug = slug
        if commit:
            category.save()
        return category
