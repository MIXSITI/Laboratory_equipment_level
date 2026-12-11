from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from bookings.models import Booking


def test_booking_statistics_with_various_statuses(
    authenticated_client,
    user,
    room,
    another_room,
):
    """Проверяет доступность и данные страницы статистики бронирований."""
    base_date = timezone.localdate() + timedelta(days=2)
    Booking.objects.create(
        room=room,
        user=user,
        booking_date=base_date,
        duration_hours=2.0,
        cost=2400.0,
        status=Booking.Status.ACTIVE,
    )
    Booking.objects.create(
        room=another_room,
        user=user,
        booking_date=base_date + timedelta(days=1),
        duration_hours=1.0,
        cost=800.0,
        status=Booking.Status.CANCELLED,
    )
    Booking.objects.create(
        room=room,
        user=user,
        booking_date=base_date + timedelta(days=2),
        duration_hours=1.5,
        cost=1800.0,
        status=Booking.Status.COMPLETED,
    )

    response = authenticated_client.get(reverse("bookings:statistics"))
    assert response.status_code == 200
    assert response.context["summary"]["total_bookings"] == 3
    assert response.context["summary"]["active_bookings"] == 1
    assert response.context["summary"]["cancelled_bookings"] == 1
    assert response.context["summary"]["completed_bookings"] == 1
    assert response.context["summary"]["total_revenue"] == 2400.0
    body = response.content.decode("utf-8")
    assert "Статистика бронирований" in body
    assert room.name in body
