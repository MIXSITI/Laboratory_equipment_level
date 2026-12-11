from datetime import timedelta

import pytest
from django.utils import timezone

from bookings.models import Booking


def test_active_manager_returns_active_bookings(booking):
    """Проверяет получение активных бронирований."""
    active_bookings = Booking.objects.active()
    assert booking in active_bookings


def test_active_manager_excludes_cancelled_bookings(cancelled_booking):
    """Проверяет исключение отменённых бронирований."""
    active_bookings = Booking.objects.active()
    assert cancelled_booking not in active_bookings


def test_active_manager_excludes_completed_bookings(completed_booking):
    """Проверяет исключение завершённых бронирований."""
    active_bookings = Booking.objects.active()
    assert completed_booking not in active_bookings


def test_cancelled_manager_returns_cancelled_bookings(cancelled_booking):
    """Проверяет получение отменённых бронирований."""
    cancelled_bookings = Booking.objects.cancelled()
    assert cancelled_booking in cancelled_bookings


def test_completed_manager_returns_completed_bookings(completed_booking):
    """Проверяет получение завершённых бронирований."""
    completed_bookings = Booking.objects.completed()
    assert completed_booking in completed_bookings


def test_for_date_returns_bookings_for_selected_date(booking):
    """Проверяет фильтрацию бронирований по дате."""
    selected_date = booking.booking_date
    bookings_for_date = Booking.objects.for_date(selected_date)
    assert booking in bookings_for_date


def test_for_date_excludes_bookings_for_other_dates(booking):
    """Проверяет исключение бронирований с другой датой."""
    another_date = booking.booking_date + timedelta(days=1)
    bookings_for_date = Booking.objects.for_date(another_date)
    assert booking not in bookings_for_date


def test_active_booking_occupies_room_on_selected_date(booking):
    """Проверяет поиск активного бронирования помещения на дату."""
    active_booking = Booking.objects.active().for_date(
        booking.booking_date
    ).filter(room=booking.room)
    assert active_booking.exists()


def test_cancelled_booking_does_not_occupy_room(cancelled_booking):
    """Проверяет, что отменённое бронирование не блокирует помещение."""
    active_booking = Booking.objects.active().for_date(
        cancelled_booking.booking_date
    ).filter(room=cancelled_booking.room)
    assert not active_booking.exists()


def test_completed_booking_does_not_occupy_room(completed_booking):
    """Проверяет, что завершённое бронирование не блокирует помещение."""
    active_booking = Booking.objects.active().for_date(
        completed_booking.booking_date
    ).filter(room=completed_booking.room)
    assert not active_booking.exists()


def test_manager_filters_three_statuses_and_for_date(user, room, another_room):
    """Проверяет active(), cancelled(), completed() и for_date() вместе."""
    target_date = timezone.localdate() + timedelta(days=5)
    other_date = target_date + timedelta(days=1)

    active_b = Booking.objects.create(
        room=room,
        user=user,
        booking_date=target_date,
        status=Booking.Status.ACTIVE,
    )
    cancelled_b = Booking.objects.create(
        room=another_room,
        user=user,
        booking_date=target_date,
        status=Booking.Status.CANCELLED,
    )
    completed_b = Booking.objects.create(
        room=room,
        user=user,
        booking_date=other_date,
        status=Booking.Status.COMPLETED,
    )

    assert list(Booking.objects.active()) == [active_b]
    assert list(Booking.objects.cancelled()) == [cancelled_b]
    assert list(Booking.objects.completed()) == [completed_b]

    date_bookings = Booking.objects.for_date(target_date)
    assert active_b in date_bookings
    assert cancelled_b in date_bookings
    assert completed_b not in date_bookings


@pytest.mark.parametrize(
    "target_status, manager_method",
    [
        (Booking.Status.ACTIVE, "active"),
        (Booking.Status.CANCELLED, "cancelled"),
        (Booking.Status.COMPLETED, "completed"),
    ],
    ids=["active", "cancelled", "completed"],
)
def test_manager_filters_by_status_parametrized(
    db,
    user,
    room,
    another_room,
    target_status,
    manager_method,
):
    """Параметризованная проверка фильтрации бронирований по статусу."""
    base_date = timezone.localdate() + timedelta(days=3)
    records = {
        Booking.Status.ACTIVE: Booking.objects.create(
            room=room,
            user=user,
            booking_date=base_date,
            status=Booking.Status.ACTIVE,
        ),
        Booking.Status.CANCELLED: Booking.objects.create(
            room=another_room,
            user=user,
            booking_date=base_date,
            status=Booking.Status.CANCELLED,
        ),
        Booking.Status.COMPLETED: Booking.objects.create(
            room=room,
            user=user,
            booking_date=base_date + timedelta(days=1),
            status=Booking.Status.COMPLETED,
        ),
    }

    queryset = getattr(Booking.objects, manager_method)()
    assert list(queryset) == [records[target_status]]
