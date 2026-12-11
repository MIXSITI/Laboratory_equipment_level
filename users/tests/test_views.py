from email import message_from_string
from email.header import decode_header
import re

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.test import override_settings
from django.urls import reverse

from bookings.models import Booking

User = get_user_model()


def test_login_page_opens(client, db):
    """Проверяет открытие страницы входа."""
    response = client.get(reverse("users:login"))
    assert response.status_code == 200


def test_user_can_login(client, user):
    """Проверяет успешный вход пользователя."""
    response = client.post(
        reverse("users:login"),
        {
            "username": user.username,
            "password": "test_password123",
        },
    )
    assert response.status_code == 302
    assert response.wsgi_request.user.is_authenticated


def test_user_cannot_login_with_wrong_password(client, user):
    """Проверяет отказ во входе при неправильном пароле."""
    response = client.post(
        reverse("users:login"),
        {
            "username": user.username,
            "password": "wrong_password",
        },
    )
    assert response.status_code == 200
    assert not response.wsgi_request.user.is_authenticated
    assert (
        "Неверное имя пользователя или пароль."
        in response.content.decode("utf-8")
    )


def test_user_can_logout(authenticated_client):
    """Проверяет выход авторизованного пользователя."""
    response = authenticated_client.post(reverse("users:logout"))
    assert response.status_code == 302
    assert not response.wsgi_request.user.is_authenticated


def test_profile_page_opens(authenticated_client):
    """Проверяет открытие страницы профиля."""
    response = authenticated_client.get(reverse("users:profile"))
    assert response.status_code == 200


def test_profile_page_contains_current_user(authenticated_client, user):
    """Проверяет передачу текущего пользователя в профиль."""
    response = authenticated_client.get(reverse("users:profile"))
    assert response.status_code == 200
    assert response.context["form"].instance == user
    body = response.content.decode("utf-8")
    assert f'value="{user.username}"' in body
    assert "readonly" in body


def test_user_can_update_profile(authenticated_client, user):
    """Проверяет изменение данных профиля без смены username."""
    response = authenticated_client.post(
        reverse("users:profile"),
        {
            "username": "hacked_username",
            "name": "Обновлённое имя",
            "email": "updated@example.com",
        },
    )
    assert response.status_code == 302
    user.refresh_from_db()
    assert user.name == "Обновлённое имя"
    assert user.email == "updated@example.com"
    assert user.username == "test_user"


def test_anonymous_user_is_redirected_from_profile(client):
    """Проверяет перенаправление неавторизованного пользователя с профиля."""
    response = client.get(reverse("users:profile"))
    assert response.status_code == 302
    assert response.url.startswith("/users/login/")


def test_profile_validation_errors(authenticated_client, another_user):
    """Проверяет отклонение пустого или дублирующегося email в профиле."""
    profile_url = reverse("users:profile")
    empty_email_res = authenticated_client.post(
        profile_url,
        {
            "name": "Тестовый пользователь",
            "email": "",
        },
    )
    assert empty_email_res.status_code == 200
    assert empty_email_res.context["form"].errors.get("email")

    dup_email_res = authenticated_client.post(
        profile_url,
        {
            "name": "Тестовый пользователь",
            "email": another_user.email.upper(),
        },
    )
    assert dup_email_res.status_code == 200
    assert (
        "Этот адрес электронной почты уже используется."
        in dup_email_res.content.decode("utf-8")
    )


def test_registration_view_and_register_done(client, user):
    """Проверяет сценарий регистрации и хеширование пароля через view."""
    reg_url = reverse("users:register")
    assert client.get(reg_url).status_code == 200

    ok_res = client.post(
        reg_url,
        {
            "username": "new_student",
            "name": "Новый Студент",
            "email": "new_student@example.com",
            "password1": "StrongPass123!",
            "password2": "StrongPass123!",
        },
    )
    assert ok_res.status_code == 302
    assert ok_res.url == reverse("users:register_done")

    done_res = client.get(reverse("users:register_done"))
    assert done_res.status_code == 200
    assert "Регистрация завершена" in done_res.content.decode("utf-8")

    created = User.objects.get(username="new_student")
    assert created.name == "Новый Студент"
    assert created.email == "new_student@example.com"
    assert created.password != "StrongPass123!"
    assert created.check_password("StrongPass123!")


def test_login_logout_navigation_links(client, user):
    """Проверяет навигацию в зависимости от статуса авторизации."""
    home_url = reverse("homepage:index")
    anon_home = client.get(home_url)
    anon_body = anon_home.content.decode("utf-8")
    assert "Войти" in anon_body
    assert "Выйти" not in anon_body

    client.post(
        reverse("users:login"),
        {
            "username": user.username,
            "password": "test_password123",
        },
    )
    auth_home = client.get(home_url)
    auth_body = auth_home.content.decode("utf-8")
    assert user.name in auth_body
    assert "Мой профиль" in auth_body
    assert "Сменить пароль" in auth_body
    assert "Выйти" in auth_body
    assert "Менеджер" not in auth_body

    logout_res = client.post(reverse("users:logout"))
    assert logout_res.status_code == 302
    assert logout_res.url == home_url
    after_logout = client.get(home_url)
    assert "Войти" in after_logout.content.decode("utf-8")


def test_password_change_flow(authenticated_client, user):
    """Проверяет смену пароля авторизованным пользователем."""
    res = authenticated_client.post(
        reverse("users:password_change"),
        {
            "old_password": "test_password123",
            "new_password1": "ChangedPassword456!",
            "new_password2": "ChangedPassword456!",
        },
    )
    assert res.status_code == 302
    assert res.url == reverse("users:password_change_done")

    done = authenticated_client.get(reverse("users:password_change_done"))
    assert done.status_code == 200
    assert "Пароль успешно изменён" in done.content.decode("utf-8")

    user.refresh_from_db()
    assert user.check_password("ChangedPassword456!")


def test_password_reset_filebased_email_and_token_invalidation(
    client,
    user,
    tmp_path,
):
    """Проверяет сброс пароля через файловый email-бэкенд и токен."""
    with override_settings(
        EMAIL_BACKEND="django.core.mail.backends.filebased.EmailBackend",
        EMAIL_FILE_PATH=str(tmp_path),
    ):
        unknown_res = client.post(
            reverse("users:password_reset"),
            {"email": "nonexistent@example.com"},
        )
        assert unknown_res.status_code == 302
        assert unknown_res.url == reverse("users:password_reset_done")
        assert list(tmp_path.iterdir()) == []

        reset_res = client.post(
            reverse("users:password_reset"),
            {"email": user.email},
        )
        assert reset_res.status_code == 302
        assert reset_res.url == reverse("users:password_reset_done")

        email_files = list(tmp_path.iterdir())
        assert len(email_files) == 1
        email_text = email_files[0].read_text(encoding="utf-8")

        msg = message_from_string(email_text)
        subject_parts = decode_header(msg["Subject"])
        decoded_subject = "".join(
            part.decode(enc or "utf-8") if isinstance(part, bytes) else part
            for part, enc in subject_parts
        )
        assert decoded_subject == "Восстановление пароля Roomly"
        assert "roomly@example.com" in email_text

        match = re.search(
            r"/users/password-reset/([^/]+)/([^/\s]+)/",
            email_text,
        )
        assert match is not None
        confirm_url = reverse(
            "users:password_reset_confirm",
            kwargs={
                "uidb64": match.group(1),
                "token": match.group(2),
            },
        )
        confirm_get = client.get(confirm_url, follow=True)
        assert confirm_get.status_code == 200
        assert (
            "Установка нового пароля"
            in confirm_get.content.decode("utf-8")
        )

        confirm_post = client.post(
            confirm_get.request["PATH_INFO"],
            {
                "new_password1": "ResetSuccess789!",
                "new_password2": "ResetSuccess789!",
            },
        )
        assert confirm_post.status_code == 302
        assert confirm_post.url == reverse("users:password_reset_complete")
        user.refresh_from_db()
        assert user.check_password("ResetSuccess789!")

        reused_get = client.get(confirm_url, follow=True)
        assert (
            "Ссылка для восстановления пароля недействительна"
            in reused_get.content.decode("utf-8")
        )


def test_groups_custom_permission_and_navigation_context(
    client,
    user,
    another_user,
):
    """Проверяет группы прав, пользовательское разрешение и контекст."""
    booking_ct = ContentType.objects.get_for_model(Booking)
    perms = Permission.objects.filter(
        content_type=booking_ct,
        codename__in=("view_booking", "change_booking", "cancel_booking"),
    )
    assert perms.count() == 3

    managers_group = Group.objects.create(name="Менеджеры бронирований")
    managers_group.permissions.set(perms)
    another_user.groups.add(managers_group)

    manager = User.objects.get(pk=another_user.pk)
    assert manager.has_perm("bookings.view_booking")
    assert manager.has_perm("bookings.change_booking")
    assert manager.has_perm("bookings.cancel_booking")
    assert not user.has_perm("bookings.change_booking")

    client.force_login(manager)
    home_res = client.get(reverse("homepage:index"))
    assert home_res.context["is_manager"] is True
    assert "Менеджер" in home_res.content.decode("utf-8")

    cancel_perm = Permission.objects.get(
        content_type=booking_ct,
        codename="cancel_booking",
    )
    user.user_permissions.add(cancel_perm)
    fresh_user = User.objects.get(pk=user.pk)
    assert fresh_user.has_perm("bookings.cancel_booking")

    fresh_user.user_permissions.remove(cancel_perm)
    fresh_user = User.objects.get(pk=user.pk)
    assert not fresh_user.has_perm("bookings.cancel_booking")
