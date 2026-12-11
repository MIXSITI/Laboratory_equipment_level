import pytest
from django.db.models import ProtectedError

from bookings.models import Booking


def test_booking_creation(booking):
    """Проверяет создание бронирования."""
    assert booking.pk is not None
    assert booking.booking_date is not None
    assert booking.status == Booking.Status.ACTIVE
    assert booking.user.username == "test_user"
    assert booking.room.name == "Тестовая переговорная"


def test_booking_relations(booking, user, room):
    """Проверяет связи бронирования с пользователем и помещением."""
    assert booking.user == user
    assert booking.room == room
    assert booking in user.bookings.all()
    assert booking in room.bookings.all()


def test_booking_str(booking):
    """Проверяет строковое представление бронирования."""
    expected = f"{booking.room} — {booking.booking_date} ({booking.user})"
    assert str(booking) == expected


def test_on_delete_protect_and_cancel_method(booking):
    """Проверяет защиту удаления помещения и метод cancel()."""
    with pytest.raises(ProtectedError):
        booking.room.delete()

    booking.cancel()
    booking.refresh_from_db()
    assert booking.status == Booking.Status.CANCELLED
    assert booking.get_status_display() == "Отменено"
