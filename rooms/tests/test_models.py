from datetime import timedelta

from django.utils import timezone

from bookings.models import Booking
from rooms.models import Room


def test_room_and_related_booking_creation(db, user):
    """Проверяет создание помещения, связанного бронирования и str(room)."""
    room = Room.objects.create(
        name="Лаборатория оптики",
        inventory_number="EQ-404",
        capacity=12,
        hourly_rate=1500.0,
    )
    booking_date = timezone.localdate() + timedelta(days=3)
    booking = Booking.objects.create(
        room=room,
        user=user,
        booking_date=booking_date,
        duration_hours=2.0,
        cost=3000.0,
        status=Booking.Status.ACTIVE,
    )

    assert room.pk is not None
    assert booking.pk is not None
    assert room.name == "Лаборатория оптики"
    assert room.capacity == 12
    assert booking.room == room
    assert booking in room.bookings.all()
    assert str(room) == "Лаборатория оптики"


def test_room_slug_max_length_protection(db):
    """Проверяет ограничение длины slug при длинном названии."""
    long_name = "Щ" * 200
    long_room = Room.objects.create(name=long_name, capacity=10)
    assert len(long_room.slug) <= 180
    assert long_room.slug.endswith(f"-{long_room.pk}")


def test_room_slug_get_absolute_url(db):
    """Проверяет генерацию slug и get_absolute_url()."""
    room = Room.objects.create(
        name="Спектрофотометр UV-1800",
        inventory_number="EQ-301",
        capacity=30,
        hourly_rate=1200.0,
    )
    expected_slug = f"spektrofotometr-uv-1800-{room.pk}"
    assert room.slug == expected_slug
    assert room.get_absolute_url() == f"/rooms/{expected_slug}/"


def test_generated_field_is_large(db):
    """Проверяет вычисляемое поле is_large при обновлении вместимости."""
    small_room = Room.objects.create(name="Аудитория 401", capacity=30)
    large_room = Room.objects.create(name="Актовый зал", capacity=60)
    small_room.refresh_from_db()
    large_room.refresh_from_db()
    assert small_room.is_large is False
    assert large_room.is_large is True

    small_room.capacity = 55
    small_room.save()
    small_room.refresh_from_db()
    assert small_room.is_large is True


def test_room_readiness_and_suitability(room, maintenance_room):
    """Проверяет методы готовности и проверки допуска помещения."""
    assert room.is_ready is True
    assert room.check_readiness() == "Оборудование готово к работе"
    assert maintenance_room.is_ready is False
    assert (
        maintenance_room.check_readiness()
        == "Оборудование на техническом обслуживании"
    )
    broken = Room.objects.create(
        name="Неисправный стенд",
        capacity=5,
        operational=False,
    )
    assert broken.is_ready is False
    assert broken.check_readiness() == "Оборудование неисправно"
    assert room.is_suitable_for(room.capacity) is True
    assert room.is_suitable_for(room.capacity + 1) is False
    assert maintenance_room.is_suitable_for_level(2) is True
    assert maintenance_room.is_suitable_for_level(1) is False
