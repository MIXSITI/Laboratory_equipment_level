from django.urls import reverse


def test_bookings_list_url():
    """Проверяет URL списка бронирований."""
    assert reverse("bookings:bookings") == "/bookings/"


def test_booking_create_url():
    """Проверяет URL создания бронирования."""
    assert reverse("bookings:booking_create") == "/bookings/create/"


def test_booking_statistics_url():
    """Проверяет URL статистики бронирований."""
    assert reverse("bookings:statistics") == "/bookings/statistics/"


def test_booking_detail_url(booking):
    """Проверяет URL просмотра отдельного бронирования."""
    assert (
        reverse("bookings:detail", kwargs={"booking_id": booking.pk})
        == f"/bookings/{booking.pk}/"
    )


def test_booking_update_url(booking):
    """Проверяет URL редактирования бронирования."""
    assert (
        reverse("bookings:booking_update", kwargs={"booking_id": booking.pk})
        == f"/bookings/{booking.pk}/edit/"
    )


def test_booking_cancel_url(booking):
    """Проверяет URL отмены бронирования."""
    assert (
        reverse("bookings:booking_cancel", kwargs={"booking_id": booking.pk})
        == f"/bookings/{booking.pk}/cancel/"
    )
