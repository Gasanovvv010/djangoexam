import shutil
import tempfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import Category, Favorite, LessonRequest, Offer, Review, User


TEST_MEDIA_ROOT = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=TEST_MEDIA_ROOT)
class SkillSwapTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(TEST_MEDIA_ROOT, ignore_errors=True)

    def setUp(self):
        self.category = Category.objects.create(name="Testing", slug="testing")
        self.owner = User.objects.create_user(username="owner", email="owner@example.com", password="safe-password-123")
        self.student = User.objects.create_user(username="student", email="student@example.com", password="safe-password-123")
        self.other = User.objects.create_user(username="other", email="other@example.com", password="safe-password-123")
        self.admin = User.objects.create_user(username="admin", password="safe-password-123", is_staff=True)
        self.offer = self.make_offer()

    def image(self):
        content = b"GIF87a\x01\x00\x01\x00\x80\x01\x00\x00\x00\x00ccc,\x00\x00\x00\x00\x01\x00\x01\x00\x00\x02\x02D\x01\x00;"
        return SimpleUploadedFile("skill.gif", content, content_type="image/gif")

    def make_offer(self, status=Offer.Status.PUBLISHED, author=None, title="Learn Django basics"):
        return Offer.objects.create(
            title=title,
            description="A useful and practical lesson for new Django learners.",
            image=self.image(),
            category=self.category,
            level=Offer.Level.BEGINNER,
            lesson_format=Offer.Format.ONLINE,
            duration_minutes=60,
            author=author or self.owner,
            status=status,
        )

    def test_guest_sees_only_published_offers(self):
        draft = self.make_offer(status=Offer.Status.DRAFT, title="Private Django draft")
        response = self.client.get(reverse("explore"))
        self.assertContains(response, self.offer.title)
        self.assertNotContains(response, draft.title)
        self.assertEqual(self.client.get(reverse("offer_detail", args=[draft.pk])).status_code, 404)

    def test_owner_can_view_private_offer(self):
        draft = self.make_offer(status=Offer.Status.DRAFT)
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse("offer_detail", args=[draft.pk])).status_code, 200)

    def test_user_cannot_edit_another_users_offer(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse("offer_edit", args=[self.offer.pk]))
        self.assertEqual(response.status_code, 403)

    def test_editing_published_offer_sends_it_to_moderation(self):
        self.client.force_login(self.owner)
        data = {
            "title": "Updated Django lesson",
            "description": "An updated useful and practical lesson for Django learners.",
            "category": self.category.pk,
            "level": Offer.Level.INTERMEDIATE,
            "lesson_format": Offer.Format.ONLINE,
            "duration_minutes": 90,
        }
        response = self.client.post(reverse("offer_edit", args=[self.offer.pk]), data)
        self.assertEqual(response.status_code, 302)
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.status, Offer.Status.PENDING)

    def test_banned_user_cannot_create_or_request(self):
        self.student.is_banned = True
        self.student.save()
        self.client.force_login(self.student)
        create_response = self.client.get(reverse("offer_create"))
        request_response = self.client.get(reverse("request_create", args=[self.offer.pk]))
        self.assertRedirects(create_response, reverse("explore"))
        self.assertRedirects(request_response, reverse("offer_detail", args=[self.offer.pk]))

    def test_user_cannot_request_own_offer(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse("request_create", args=[self.offer.pk]), {"message": "Please book me"})
        self.assertRedirects(response, reverse("offer_detail", args=[self.offer.pk]))
        self.assertFalse(LessonRequest.objects.exists())

    def test_duplicate_active_request_is_rejected(self):
        LessonRequest.objects.create(offer=self.offer, requester=self.student)
        self.client.force_login(self.student)
        response = self.client.post(reverse("request_create", args=[self.offer.pk]), {"message": "A second request"})
        self.assertRedirects(response, reverse("offer_detail", args=[self.offer.pk]))
        self.assertEqual(LessonRequest.objects.count(), 1)

    def test_offer_owner_controls_request_workflow(self):
        lesson_request = LessonRequest.objects.create(offer=self.offer, requester=self.student)
        self.client.force_login(self.other)
        self.assertEqual(self.client.post(reverse("request_status", args=[lesson_request.pk, "accept"])).status_code, 403)
        self.client.force_login(self.owner)
        self.client.post(reverse("request_status", args=[lesson_request.pk, "accept"]))
        lesson_request.refresh_from_db()
        self.assertEqual(lesson_request.status, LessonRequest.Status.ACCEPTED)
        self.client.post(reverse("request_status", args=[lesson_request.pk, "complete"]))
        lesson_request.refresh_from_db()
        self.assertEqual(lesson_request.status, LessonRequest.Status.COMPLETED)

    def test_review_requires_completed_lesson(self):
        lesson_request = LessonRequest.objects.create(offer=self.offer, requester=self.student)
        self.client.force_login(self.student)
        response = self.client.get(reverse("review_manage", args=[lesson_request.pk]))
        self.assertEqual(response.status_code, 404)

    def test_student_can_create_and_update_one_review(self):
        lesson_request = LessonRequest.objects.create(offer=self.offer, requester=self.student, status=LessonRequest.Status.COMPLETED)
        self.client.force_login(self.student)
        url = reverse("review_manage", args=[lesson_request.pk])
        self.client.post(url, {"rating": 5, "text": "A very useful lesson"})
        self.assertEqual(Review.objects.count(), 1)
        self.client.post(url, {"rating": 4, "text": "Useful after another look"})
        self.assertEqual(Review.objects.count(), 1)
        self.assertEqual(Review.objects.get().rating, 4)

    def test_favorite_can_be_added_and_removed(self):
        self.client.force_login(self.student)
        url = reverse("toggle_favorite", args=[self.offer.pk])
        self.client.post(url)
        self.assertTrue(Favorite.objects.filter(user=self.student, offer=self.offer).exists())
        self.client.post(url)
        self.assertFalse(Favorite.objects.filter(user=self.student, offer=self.offer).exists())

    def test_admin_can_publish_pending_offer(self):
        self.offer.status = Offer.Status.PENDING
        self.offer.save()
        self.client.force_login(self.admin)
        self.client.post(reverse("moderate_offer", args=[self.offer.pk, "publish"]))
        self.offer.refresh_from_db()
        self.assertEqual(self.offer.status, Offer.Status.PUBLISHED)

    def test_regular_user_cannot_open_moderation(self):
        self.client.force_login(self.student)
        response = self.client.get(reverse("moderation"))
        self.assertEqual(response.status_code, 302)

    def test_only_superuser_can_assign_admin(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("toggle_admin", args=[self.student.pk]))
        self.assertEqual(response.status_code, 302)
        self.student.refresh_from_db()
        self.assertFalse(self.student.is_staff)
        superuser = User.objects.create_superuser(username="super", password="safe-password-123")
        self.client.force_login(superuser)
        self.client.post(reverse("toggle_admin", args=[self.student.pk]))
        self.student.refresh_from_db()
        self.assertTrue(self.student.is_staff)
