from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone

from bookings.models import Booking
from rooms.models import Room

User = get_user_model()


@pytest.fixture
def user(db):
    """Создаёт тестового пользователя."""
    return User.objects.create_user(
        username="test_user",
        email="test_user@example.com",
        password="test_password123",
        name="Тестовый пользователь",
        role=User.ROLE_STUDENT,
        access_level=2,
        briefing_passed=True,
    )


@pytest.fixture
def another_user(db):
    """Создаёт второго тестового пользователя."""
    return User.objects.create_user(
        username="another_user",
        email="another_user@example.com",
        password="test_password123",
        name="Другой пользователь",
        role=User.ROLE_STAFF,
        access_level=3,
        briefing_passed=True,
    )


@pytest.fixture
def room(db):
    """Создаёт тестовое помещение."""
    return Room.objects.create(
        name="Тестовая переговорная",
        inventory_number="EQ-301",
        capacity=6,
        operational=True,
        under_maintenance=False,
        required_level=1,
        hourly_rate=1200.0,
    )


@pytest.fixture
def another_room(db):
    """Создаёт второе тестовое помещение."""
    return Room.objects.create(
        name="Осциллограф DSO-X 2024A",
        inventory_number="EQ-110",
        capacity=20,
        operational=True,
        under_maintenance=False,
        required_level=1,
        hourly_rate=800.0,
    )


@pytest.fixture
def maintenance_room(db):
    """Создаёт помещение на техническом обслуживании."""
    return Room.objects.create(
        name="3D-принтер на ТО",
        inventory_number="EQ-220",
        capacity=10,
        operational=True,
        under_maintenance=True,
        required_level=2,
        hourly_rate=600.0,
    )


@pytest.fixture
def booking(db, user, room):
    """Создаёт активное бронирование на будущую дату."""
    return Booking.objects.create(
        booking_date=timezone.localdate() + timedelta(days=1),
        room=room,
        user=user,
        duration_hours=1.0,
        cost=1200.0,
        status=Booking.Status.ACTIVE,
    )


@pytest.fixture
def another_user_booking(db, another_user, room):
    """Создаёт активное бронирование второго пользователя."""
    return Booking.objects.create(
        booking_date=timezone.localdate() + timedelta(days=2),
        room=room,
        user=another_user,
        duration_hours=1.5,
        cost=1800.0,
        status=Booking.Status.ACTIVE,
    )


@pytest.fixture
def cancelled_booking(db, user, room):
    """Создаёт отменённое бронирование."""
    return Booking.objects.create(
        booking_date=timezone.localdate() + timedelta(days=1),
        room=room,
        user=user,
        duration_hours=1.0,
        cost=1200.0,
        status=Booking.Status.CANCELLED,
    )


@pytest.fixture
def completed_booking(db, user, room):
    """Создаёт завершённое бронирование."""
    return Booking.objects.create(
        booking_date=timezone.localdate() + timedelta(days=1),
        room=room,
        user=user,
        duration_hours=1.0,
        cost=1200.0,
        status=Booking.Status.COMPLETED,
    )


@pytest.fixture
def authenticated_client(client, user):
    """Возвращает клиент с авторизованным пользователем."""
    client.force_login(user)
    return client
