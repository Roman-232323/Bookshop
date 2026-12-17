from django.test import TestCase

from .models import User


class AccountTests(TestCase):
    def test_signup_login_logout(self):
        password = "LocalCheck-839!"
        response = self.client.post("/accounts/signup/", {
            "username": "roman", "email": "r@example.org",
            "password1": password, "password2": password,
        })
        self.assertRedirects(response, "/")
        self.assertEqual(self.client.session["_auth_user_id"], str(User.objects.get().pk))
        self.assertEqual(self.client.get("/accounts/logout/").status_code, 405)
        self.client.post("/accounts/logout/")
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertRedirects(self.client.post("/accounts/login/", {
            "username": "roman", "password": password,
        }), "/")


    def test_profile_birth_date(self):
        user = User.objects.create_user("test")
        self.client.force_login(user)
        url = "/accounts/profile/"
        self.assertContains(self.client.post(url, {"birth_date": "2999-01-01"}), "в будущем")
        self.assertRedirects(self.client.post(url, {"birth_date": "2000-05-01"}), url)
        user.refresh_from_db()
        self.assertEqual(user.birth_date.isoformat(), "2000-05-01")
