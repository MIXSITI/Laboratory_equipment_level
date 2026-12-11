from users.forms import CustomUserCreationForm, UserProfileForm


def test_registration_form_valid_data(db):
    """Проверяет корректность данных регистрации."""
    form = CustomUserCreationForm(
        data={
            "username": "new_user",
            "email": "new_user@example.com",
            "name": "Новый пользователь",
            "password1": "StrongPassword123!",
            "password2": "StrongPassword123!",
        }
    )
    assert form.is_valid()


def test_registration_form_rejects_different_passwords(db):
    """Проверяет несовпадение пароля и его подтверждения."""
    form = CustomUserCreationForm(
        data={
            "username": "new_user",
            "email": "new_user@example.com",
            "name": "Новый пользователь",
            "password1": "StrongPassword123!",
            "password2": "AnotherPassword123!",
        }
    )
    assert not form.is_valid()
    assert form.errors


def test_registration_form_rejects_existing_username(user):
    """Проверяет запрет повторной регистрации с тем же username."""
    form = CustomUserCreationForm(
        data={
            "username": user.username,
            "email": "another@example.com",
            "name": "Другой пользователь",
            "password1": "StrongPassword123!",
            "password2": "StrongPassword123!",
        }
    )
    assert not form.is_valid()
    assert form.errors


def test_registration_form_rejects_existing_email(user):
    """Проверяет запрет регистрации с уже занятым email."""
    form = CustomUserCreationForm(
        data={
            "username": "unique_user",
            "email": user.email.upper(),
            "name": "Уникальный пользователь",
            "password1": "StrongPassword123!",
            "password2": "StrongPassword123!",
        }
    )
    assert not form.is_valid()
    assert "email" in form.errors


def test_registration_form_rejects_password_same_as_username(db):
    """Проверяет запрет совпадения пароля и имени пользователя."""
    form = CustomUserCreationForm(
        data={
            "username": "new_student",
            "email": "new_student@example.com",
            "name": "Новый студент",
            "password1": "new_student",
            "password2": "new_student",
        }
    )
    assert not form.is_valid()
    assert "password2" in form.errors


def test_user_profile_form_validation(user, another_user):
    """Проверяет валидацию формы редактирования профиля."""
    valid_form = UserProfileForm(
        data={
            "name": "Обновлённое имя",
            "email": user.email,
        },
        instance=user,
    )
    assert valid_form.is_valid()

    dup_email_form = UserProfileForm(
        data={
            "name": "Обновлённое имя",
            "email": another_user.email.upper(),
        },
        instance=user,
    )
    assert not dup_email_form.is_valid()
    assert "email" in dup_email_form.errors
