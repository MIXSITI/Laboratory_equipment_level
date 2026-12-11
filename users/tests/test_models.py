from django.contrib.auth import get_user_model

User = get_user_model()


def test_user_creation(user):
    """Проверяет создание пользователя."""
    assert user.pk is not None
    assert user.username == "test_user"
    assert user.email == "test_user@example.com"
    assert user.name == "Тестовый пользователь"


def test_user_password_is_hashed(user):
    """Проверяет хранение пароля в хешированном виде."""
    assert user.password != "test_password123"
    assert user.check_password("test_password123")


def test_user_str(user, db):
    """Проверяет строковое представление пользователя."""
    assert str(user) == user.name
    no_name_user = User.objects.create_user(
        username="plain_user",
        email="plain@example.com",
        password="test_password123",
    )
    assert str(no_name_user) == "plain_user"


def test_custom_user_model_and_methods(user, db):
    """Проверяет свойства и методы пользовательской модели."""
    assert get_user_model() is User
    assert User.REQUIRED_FIELDS == ["email", "name"]
    assert user.is_student() is True
    assert user.has_access(2) is True
    assert user.has_access(3) is False

    untrained = User.objects.create_user(
        username="untrained_user",
        email="untrained@example.com",
        name="Без инструктажа",
        password="test_password123",
        access_level=3,
        briefing_passed=False,
    )
    assert untrained.has_access(1) is False


def test_user_reverse_bookings_relation(user, another_user, booking):
    """Проверяет обратную связь пользователя с бронированиями."""
    assert user.bookings.count() == 1
    assert another_user.bookings.count() == 0
