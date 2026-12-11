from datetime import timedelta

from django.utils import timezone

from bookings.forms import BookingFilterForm, BookingForm


def test_booking_form_valid_data(room):
    """Проверяет корректность данных нового бронирования."""
    booking_date = timezone.localdate() + timedelta(days=1)
    form = BookingForm(
        data={
            "booking_date": booking_date,
            "room": room.pk,
            "duration_hours": 1.5,
        }
    )
    assert form.is_valid()
    assert form.cleaned_data["booking_date"] == booking_date
    assert form.cleaned_data["room"] == room
    assert form.cleaned_data["duration_hours"] == 1.5


def test_booking_form_rejects_past_date(room):
    """Проверяет запрет бронирования на прошедшую дату."""
    booking_date = timezone.localdate() - timedelta(days=1)
    form = BookingForm(
        data={
            "booking_date": booking_date,
            "room": room.pk,
            "duration_hours": 1.0,
        }
    )
    assert not form.is_valid()
    assert form.errors


def test_booking_form_rejects_occupied_room(booking):
    """Проверяет запрет повторного активного бронирования."""
    form = BookingForm(
        data={
            "booking_date": booking.booking_date,
            "room": booking.room.pk,
            "duration_hours": 1.0,
        }
    )
    assert not form.is_valid()
    assert form.errors


def test_booking_form_accepts_cancelled_booking_room(cancelled_booking):
    """Проверяет доступность помещения после отмены бронирования."""
    form = BookingForm(
        data={
            "booking_date": cancelled_booking.booking_date,
            "room": cancelled_booking.room.pk,
            "duration_hours": 1.0,
        }
    )
    assert form.is_valid()


def test_booking_form_accepts_completed_booking_room(completed_booking):
    """Проверяет доступность помещения после завершения бронирования."""
    form = BookingForm(
        data={
            "booking_date": completed_booking.booking_date,
            "room": completed_booking.room.pk,
            "duration_hours": 1.0,
        }
    )
    assert form.is_valid()


def test_booking_form_accepts_current_booking_data(booking):
    """Проверяет редактирование бронирования без изменения даты и комнаты."""
    form = BookingForm(
        data={
            "booking_date": booking.booking_date,
            "room": booking.room.pk,
            "duration_hours": booking.duration_hours,
        },
        instance=booking,
    )
    assert form.is_valid()


def test_booking_form_rejects_unready_room(maintenance_room):
    """Проверяет запрет бронирования помещения на техобслуживании."""
    form = BookingForm(
        data={
            "booking_date": timezone.localdate() + timedelta(days=2),
            "room": maintenance_room.pk,
            "duration_hours": 1.0,
        }
    )
    assert not form.is_valid()
    assert form.errors


def test_booking_form_rejects_invalid_duration(room):
    """Проверяет валидацию длительности бронирования."""
    form = BookingForm(
        data={
            "booking_date": timezone.localdate() + timedelta(days=2),
            "room": room.pk,
            "duration_hours": 20.0,
        }
    )
    assert not form.is_valid()
    assert "duration_hours" in form.errors


def test_booking_filter_form_fields(db):
    """Проверяет структуру формы фильтрации бронирований."""
    unbound = BookingFilterForm(None)
    assert not unbound.is_bound
    assert "user" not in unbound.fields
    assert "role" not in unbound.fields
    sort_keys = [choice[0] for choice in unbound.fields["sort"].choices]
    assert "user" not in sort_keys
