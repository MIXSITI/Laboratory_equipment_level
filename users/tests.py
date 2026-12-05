from datetime import date
from pathlib import Path
import re

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase, override_settings
from django.urls import reverse

from bookings.models import Booking
from rooms.models import Room
from users.models import User


class UsersModelTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.student = User.objects.create_user(
            username="ivanov",
            password="StudentPassword123!",
            name="Иванов Алексей Сергеевич",
            email="ivanov@edu.mirea.ru",
            role=User.ROLE_STUDENT,
            access_level=2,
            briefing_passed=True,
        )
        cls.untrained = User.objects.create_user(
            username="petrov",
            password="StudentPassword123!",
            name="Петров Дмитрий Иванович",
            email="petrov@edu.mirea.ru",
            role=User.ROLE_STUDENT,
            access_level=3,
            briefing_passed=False,
        )
        cls.room = Room.objects.create(
            name="Осциллограф DSO-X 2024A",
            capacity=25,
            required_level=1,
        )
        Booking.objects.create(
            room=cls.room,
            user=cls.student,
            booking_date=date(2026, 10, 1),
        )

    def test_custom_user_model_and_methods(self):
        self.assertIs(get_user_model(), User)
        self.assertEqual(User.REQUIRED_FIELDS, ["email", "name"])
        self.assertEqual(str(self.student), "Иванов Алексей Сергеевич")
        self.assertTrue(self.student.is_student())
        self.assertTrue(self.student.has_access(2))
        self.assertFalse(self.student.has_access(3))
        self.assertFalse(self.untrained.has_access(1))

    def test_user_reverse_bookings_relation(self):
        self.assertEqual(self.student.bookings.count(), 1)
        self.assertEqual(self.untrained.bookings.count(), 0)


class UsersAuthProfilePasswordTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(
            username="alex_user",
            email="alex@example.com",
            name="Алексей Тестовый",
            password="InitialPassword123!",
        )
        cls.other_user = User.objects.create_user(
            username="maria_user",
            email="maria@example.com",
            name="Мария Сотрудник",
            password="MariaPassword123!",
            role=User.ROLE_STAFF,
        )

    def test_registration_validation_and_register_done(self):
        reg_url = reverse("users:register")
        get_res = self.client.get(reg_url)
        self.assertEqual(get_res.status_code, 200)

        dup_res = self.client.post(
            reg_url,
            {
                "username": "alex_user",
                "name": "Дубль",
                "email": "dup@example.com",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        self.assertEqual(dup_res.status_code, 200)
        self.assertTrue(dup_res.context["form"].errors.get("username"))

        mismatch_res = self.client.post(
            reg_url,
            {
                "username": "new_student",
                "name": "Новый Студент",
                "email": "new@example.com",
                "password1": "StrongPass123!",
                "password2": "DifferentPass123!",
            },
        )
        self.assertEqual(mismatch_res.status_code, 200)
        self.assertTrue(mismatch_res.context["form"].errors.get("password2"))

        bad_email_res = self.client.post(
            reg_url,
            {
                "username": "new_student",
                "name": "Новый Студент",
                "email": "not-an-email",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        self.assertEqual(bad_email_res.status_code, 200)
        self.assertTrue(bad_email_res.context["form"].errors.get("email"))

        bad_username_res = self.client.post(
            reg_url,
            {
                "username": "bad user!",
                "name": "Новый Студент",
                "email": "new@example.com",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        self.assertEqual(bad_username_res.status_code, 200)
        self.assertTrue(
            bad_username_res.context["form"].errors.get("username")
        )

        dup_email_res = self.client.post(
            reg_url,
            {
                "username": "new_student",
                "name": "Новый Студент",
                "email": "ALEX@example.com",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        self.assertEqual(dup_email_res.status_code, 200)
        self.assertContains(
            dup_email_res,
            "Этот адрес электронной почты уже используется.",
        )

        same_pass_res = self.client.post(
            reg_url,
            {
                "username": "new_student",
                "name": "Новый Студент",
                "email": "new@example.com",
                "password1": "new_student",
                "password2": "new_student",
            },
        )
        self.assertEqual(same_pass_res.status_code, 200)
        self.assertContains(
            same_pass_res,
            "Пароль не должен совпадать с именем пользователя.",
        )

        ok_res = self.client.post(
            reg_url,
            {
                "username": "new_student",
                "name": "Новый Студент",
                "email": "new@example.com",
                "password1": "StrongPass123!",
                "password2": "StrongPass123!",
            },
        )
        self.assertRedirects(ok_res, reverse("users:register_done"))
        done_res = self.client.get(reverse("users:register_done"))
        self.assertContains(done_res, "Регистрация завершена")

        created = User.objects.get(username="new_student")
        self.assertEqual(created.name, "Новый Студент")
        self.assertEqual(created.email, "new@example.com")
        self.assertTrue(created.check_password("StrongPass123!"))
        self.assertNotEqual(created.password, "StrongPass123!")

    def test_login_logout_and_navigation(self):
        home_url = reverse("homepage:index")
        anon_home = self.client.get(home_url)
        self.assertContains(anon_home, "Войти")
        self.assertNotContains(anon_home, "Выйти")

        bad_login = self.client.post(
            reverse("users:login"),
            {
                "username": "alex_user",
                "password": "WrongPassword!",
            },
        )
        self.assertEqual(bad_login.status_code, 200)
        self.assertContains(
            bad_login,
            "Неверное имя пользователя или пароль.",
        )

        good_login = self.client.post(
            reverse("users:login"),
            {
                "username": "alex_user",
                "password": "InitialPassword123!",
            },
        )
        self.assertRedirects(good_login, home_url)

        auth_home = self.client.get(home_url)
        self.assertContains(auth_home, "Алексей Тестовый")
        self.assertContains(auth_home, "Мой профиль")
        self.assertContains(auth_home, "Сменить пароль")
        self.assertContains(auth_home, "Выйти")
        self.assertNotContains(auth_home, "Менеджер")

        logout_res = self.client.post(reverse("users:logout"))
        self.assertRedirects(logout_res, home_url)
        after_logout = self.client.get(home_url)
        self.assertContains(after_logout, "Войти")

    def test_profile_requires_login_and_updates_without_username_change(self):
        profile_url = reverse("users:profile")
        anon_res = self.client.get(profile_url)
        self.assertRedirects(
            anon_res,
            f"{reverse('users:login')}?next={profile_url}",
        )

        self.client.force_login(self.user)
        get_res = self.client.get(profile_url)
        self.assertEqual(get_res.status_code, 200)
        self.assertContains(get_res, 'value="alex_user"')
        self.assertContains(get_res, "readonly")

        empty_email_res = self.client.post(
            profile_url,
            {
                "name": "Алексей Тестовый",
                "email": "",
            },
        )
        self.assertEqual(empty_email_res.status_code, 200)
        self.assertTrue(empty_email_res.context["form"].errors.get("email"))

        dup_email_res = self.client.post(
            profile_url,
            {
                "name": "Алексей Тестовый",
                "email": "MARIA@example.com",
            },
        )
        self.assertEqual(dup_email_res.status_code, 200)
        self.assertContains(
            dup_email_res,
            "Этот адрес электронной почты уже используется.",
        )

        post_res = self.client.post(
            profile_url,
            {
                "username": "hacked_username",
                "name": "Алексей Обновлённый",
                "email": "alex_new@example.com",
            },
        )
        self.assertRedirects(post_res, profile_url)
        self.user.refresh_from_db()
        self.assertEqual(self.user.username, "alex_user")
        self.assertEqual(self.user.name, "Алексей Обновлённый")
        self.assertEqual(self.user.email, "alex_new@example.com")

    def test_password_change_flow(self):
        self.client.force_login(self.user)
        res = self.client.post(
            reverse("users:password_change"),
            {
                "old_password": "InitialPassword123!",
                "new_password1": "ChangedPassword456!",
                "new_password2": "ChangedPassword456!",
            },
        )
        self.assertRedirects(res, reverse("users:password_change_done"))
        done = self.client.get(reverse("users:password_change_done"))
        self.assertContains(done, "Пароль успешно изменён")

        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("ChangedPassword456!"))

    def test_password_reset_filebased_email_and_token_invalidation(self):
        import tempfile

        with tempfile.TemporaryDirectory() as email_dir:
            with override_settings(
                EMAIL_BACKEND=(
                    "django.core.mail.backends.filebased.EmailBackend"
                ),
                EMAIL_FILE_PATH=email_dir,
            ):
                unknown_res = self.client.post(
                    reverse("users:password_reset"),
                    {"email": "nonexistent@example.com"},
                )
                self.assertRedirects(
                    unknown_res,
                    reverse("users:password_reset_done"),
                )
                self.assertEqual(list(Path(email_dir).iterdir()), [])

                reset_res = self.client.post(
                    reverse("users:password_reset"),
                    {"email": "alex@example.com"},
                )
                self.assertRedirects(
                    reset_res,
                    reverse("users:password_reset_done"),
                )
                email_files = list(Path(email_dir).iterdir())
                self.assertEqual(len(email_files), 1)
                email_text = email_files[0].read_text(encoding="utf-8")

                from email import message_from_string
                from email.header import decode_header

                msg = message_from_string(email_text)
                subject_parts = decode_header(msg["Subject"])
                decoded_subject = "".join(
                    part.decode(enc or "utf-8")
                    if isinstance(part, bytes)
                    else part
                    for part, enc in subject_parts
                )
                self.assertEqual(
                    decoded_subject,
                    "Восстановление пароля Roomly",
                )
                self.assertIn("roomly@example.com", email_text)

                match = re.search(
                    r"/users/password-reset/([^/]+)/([^/\s]+)/",
                    email_text,
                )
                self.assertIsNotNone(match)
                confirm_url = reverse(
                    "users:password_reset_confirm",
                    kwargs={
                        "uidb64": match.group(1),
                        "token": match.group(2),
                    },
                )
                confirm_get = self.client.get(confirm_url, follow=True)
                self.assertEqual(confirm_get.status_code, 200)
                self.assertContains(confirm_get, "Установка нового пароля")

                confirm_post = self.client.post(
                    confirm_get.request["PATH_INFO"],
                    {
                        "new_password1": "ResetSuccess789!",
                        "new_password2": "ResetSuccess789!",
                    },
                )
                self.assertRedirects(
                    confirm_post,
                    reverse("users:password_reset_complete"),
                )
                self.user.refresh_from_db()
                self.assertTrue(self.user.check_password("ResetSuccess789!"))

                reused_get = self.client.get(confirm_url, follow=True)
                self.assertContains(
                    reused_get,
                    "Ссылка для восстановления пароля недействительна",
                )

    def test_groups_custom_permission_and_navigation_context(self):
        booking_ct = ContentType.objects.get_for_model(Booking)
        perms = Permission.objects.filter(
            content_type=booking_ct,
            codename__in=("view_booking", "change_booking", "cancel_booking"),
        )
        self.assertEqual(perms.count(), 3)

        managers_group = Group.objects.create(name="Менеджеры бронирований")
        managers_group.permissions.set(perms)
        self.other_user.groups.add(managers_group)

        manager = User.objects.get(pk=self.other_user.pk)
        self.assertTrue(manager.has_perm("bookings.view_booking"))
        self.assertTrue(manager.has_perm("bookings.change_booking"))
        self.assertTrue(manager.has_perm("bookings.cancel_booking"))
        self.assertFalse(self.user.has_perm("bookings.change_booking"))

        self.client.force_login(manager)
        home_res = self.client.get(reverse("homepage:index"))
        self.assertTrue(home_res.context["is_manager"])
        self.assertContains(home_res, "Менеджер")

        cancel_perm = Permission.objects.get(
            content_type=booking_ct,
            codename="cancel_booking",
        )
        self.user.user_permissions.add(cancel_perm)
        fresh_user = User.objects.get(pk=self.user.pk)
        self.assertTrue(fresh_user.has_perm("bookings.cancel_booking"))

        fresh_user.user_permissions.remove(cancel_perm)
        fresh_user = User.objects.get(pk=self.user.pk)
        self.assertFalse(fresh_user.has_perm("bookings.cancel_booking"))
