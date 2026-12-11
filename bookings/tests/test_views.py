from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType
from django.test import override_settings
from django.urls import resolve, reverse
from django.utils import timezone
from django.views.generic import (
    CreateView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
)

from bookings.forms import BookingForm
from bookings.models import Booking
from bookings.views import (
    BookingCreateView,
    BookingDetailView,
    BookingListView,
    BookingUpdateView,
)
from homepage.views import HomePageView
from roomly.utils import DataMixin
from rooms.models import Room
from rooms.views import RoomDetailView


def test_bookings_list_opens(authenticated_client):
    """Проверяет открытие списка бронирований."""
    response = authenticated_client.get(reverse("bookings:bookings"))
    assert response.status_code == 200
    assert "bookings" in response.context


def test_bookings_list_contains_user_booking(authenticated_client, booking):
    """Проверяет отображение бронирования пользователя."""
    response = authenticated_client.get(reverse("bookings:bookings"))
    assert response.status_code == 200
    bookings = response.context["bookings"]
    assert len(bookings) == 1
    assert bookings[0]["id"] == booking.pk
    assert bookings[0]["booking_date"] == booking.booking_date
    assert bookings[0]["room_name"] == booking.room.name
    assert bookings[0]["user_name"] == booking.user.name


def test_another_user_sees_own_booking_in_list(
    client,
    another_user,
    another_user_booking,
):
    """Проверяет список бронирований для второго пользователя из conftest."""
    client.force_login(another_user)
    response = client.get(reverse("bookings:bookings"))
    assert response.status_code == 200
    booking_ids = [item["id"] for item in response.context["bookings"]]
    assert another_user_booking.pk in booking_ids


def test_booking_detail_opens(authenticated_client, booking):
    """Проверяет открытие страницы отдельного бронирования."""
    response = authenticated_client.get(
        reverse("bookings:detail", kwargs={"booking_id": booking.pk})
    )
    assert response.status_code == 200
    assert response.context["booking"] == booking
    body = response.content.decode("utf-8")
    assert booking.room.name in body
    assert booking.room.get_absolute_url() in body


@override_settings(DEBUG=False)
def test_booking_detail_not_found(authenticated_client):
    """Проверяет ответ 404 для несуществующего бронирования."""
    response = authenticated_client.get(
        reverse("bookings:detail", kwargs={"booking_id": 99999})
    )
    assert response.status_code == 404
    assert "404 – страница не найдена" in response.content.decode("utf-8")


def test_booking_statistics_opens(authenticated_client):
    """Проверяет открытие страницы статистики бронирований."""
    response = authenticated_client.get(reverse("bookings:statistics"))
    assert response.status_code == 200


def test_bookings_list_pagination_and_filters(
    authenticated_client,
    user,
    room,
):
    """Проверяет пагинацию и валидацию фильтров списка бронирований."""
    for day in range(1, 7):
        Booking.objects.create(
            room=room,
            user=user,
            booking_date=date(2026, 9, day),
            duration_hours=2.0,
            cost=1200.0,
            status=Booking.Status.ACTIVE,
        )

    response = authenticated_client.get(
        f"{reverse('bookings:bookings')}?room={room.pk}&sort=date"
    )
    assert response.status_code == 200
    body = response.content.decode("utf-8")
    assert "Список бронирований" in body
    assert "Всего активных бронирований по выбранным условиям: 6" in body
    assert "page=2" in body

    res_page2 = authenticated_client.get(
        f"{reverse('bookings:bookings')}?room={room.pk}&sort=date&page=2"
    )
    assert res_page2.status_code == 200

    res_invalid_page = authenticated_client.get(
        f"{reverse('bookings:bookings')}?page=999"
    )
    assert res_invalid_page.status_code == 404

    invalid_room_res = authenticated_client.get(
        f"{reverse('bookings:bookings')}?room=999999"
    )
    assert invalid_room_res.status_code == 200
    assert (
        "Проверьте корректность параметров фильтрации."
        in invalid_room_res.content.decode("utf-8")
    )

    invalid_sort_res = authenticated_client.get(
        f"{reverse('bookings:bookings')}?sort=unknown"
    )
    assert invalid_sort_res.status_code == 200
    assert (
        "Проверьте корректность параметров фильтрации."
        in invalid_sort_res.content.decode("utf-8")
    )

    invalid_date_res = authenticated_client.get(
        f"{reverse('bookings:bookings')}?date=not-a-date"
    )
    assert invalid_date_res.status_code == 200
    assert (
        "Укажите корректную дату."
        in invalid_date_res.content.decode("utf-8")
    )


def test_booking_create_get_initial_and_post_success(
    authenticated_client,
    user,
    another_user,
    room,
):
    """Проверяет создание бронирования и назначение текущего пользователя."""
    assert "user" not in BookingForm.Meta.fields
    today = timezone.localdate()
    create_url = reverse("bookings:booking_create")

    get_res = authenticated_client.get(create_url)
    assert get_res.status_code == 200
    get_body = get_res.content.decode("utf-8")
    assert "csrfmiddlewaretoken" in get_body
    assert "<title>Создание бронирования – Roomly</title>" in get_body
    assert get_res.context["form"].initial["booking_date"] == today

    post_res = authenticated_client.post(
        create_url,
        {
            "room": room.pk,
            "booking_date": (today + timedelta(days=2)).isoformat(),
            "duration_hours": "2.5",
            "notes": "Измерение спектров",
            "user": another_user.pk,
        },
    )
    assert post_res.status_code == 302
    assert post_res.url == reverse("bookings:bookings")
    created = Booking.objects.get()
    assert created.user == user
    assert created.status == Booking.Status.ACTIVE
    assert created.cost == 3000.0
    assert created.notes == "Измерение спектров"


def test_booking_create_validation_and_availability(
    authenticated_client,
    user,
    room,
    maintenance_room,
):
    """Проверяет валидацию дат, длительности и доступности помещения."""
    today = timezone.localdate()
    future_date = today + timedelta(days=3)
    create_url = reverse("bookings:booking_create")

    past_res = authenticated_client.post(
        create_url,
        {
            "room": room.pk,
            "booking_date": (today - timedelta(days=1)).isoformat(),
            "duration_hours": "1.0",
        },
    )
    assert past_res.status_code == 200
    assert (
        "Нельзя создать бронирование на прошедшую дату."
        in past_res.content.decode("utf-8")
    )

    bad_dur_res = authenticated_client.post(
        create_url,
        {
            "room": room.pk,
            "booking_date": future_date.isoformat(),
            "duration_hours": "20",
        },
    )
    assert bad_dur_res.status_code == 200
    assert (
        "Длительность бронирования не может превышать 12 часов."
        in bad_dur_res.content.decode("utf-8")
    )

    maint_res = authenticated_client.post(
        create_url,
        {
            "room": maintenance_room.pk,
            "booking_date": future_date.isoformat(),
            "duration_hours": "1.0",
        },
    )
    assert maint_res.status_code == 200
    assert "недоступен" in maint_res.content.decode("utf-8")

    Booking.objects.create(
        room=room,
        user=user,
        booking_date=future_date,
        duration_hours=1.0,
        cost=1200.0,
        status=Booking.Status.ACTIVE,
    )
    conflict_res = authenticated_client.post(
        create_url,
        {
            "room": room.pk,
            "booking_date": future_date.isoformat(),
            "duration_hours": "2.0",
        },
    )
    assert conflict_res.status_code == 200
    assert (
        "Выбранное помещение уже забронировано на эту дату."
        in conflict_res.content.decode("utf-8")
    )
    assert Booking.objects.count() == 1

    cancelled_date = today + timedelta(days=4)
    Booking.objects.create(
        room=room,
        user=user,
        booking_date=cancelled_date,
        duration_hours=1.0,
        cost=1200.0,
        status=Booking.Status.CANCELLED,
    )
    ok_after_cancel = authenticated_client.post(
        create_url,
        {
            "room": room.pk,
            "booking_date": cancelled_date.isoformat(),
            "duration_hours": "1.5",
        },
    )
    assert ok_after_cancel.status_code == 302
    assert ok_after_cancel.url == reverse("bookings:bookings")
    assert Booking.objects.active().count() == 2


def test_pr13_cbv_and_datamixin_architecture(
    authenticated_client,
    client,
    booking,
):
    """Проверяет архитектуру CBV, DataMixin и CSRF-защиту."""
    assert issubclass(HomePageView, TemplateView)
    assert issubclass(BookingListView, LoginRequiredMixin)
    assert issubclass(BookingListView, DataMixin)
    assert issubclass(BookingListView, ListView)
    assert issubclass(BookingDetailView, LoginRequiredMixin)
    assert issubclass(BookingDetailView, DataMixin)
    assert issubclass(BookingDetailView, DetailView)
    assert issubclass(BookingCreateView, LoginRequiredMixin)
    assert issubclass(BookingCreateView, DataMixin)
    assert issubclass(BookingCreateView, CreateView)
    assert issubclass(BookingUpdateView, LoginRequiredMixin)
    assert issubclass(BookingUpdateView, DataMixin)
    assert issubclass(BookingUpdateView, UpdateView)
    assert issubclass(RoomDetailView, DataMixin)
    assert issubclass(RoomDetailView, DetailView)

    for view_cls, base_cls in (
        (BookingListView, ListView),
        (BookingDetailView, DetailView),
        (BookingCreateView, CreateView),
        (BookingUpdateView, UpdateView),
    ):
        mro = view_cls.__mro__
        assert mro[1] is LoginRequiredMixin
        assert mro.index(DataMixin) < mro.index(base_cls)
    assert RoomDetailView.__mro__[1] is DataMixin

    assert resolve("/").func.view_class is HomePageView
    assert resolve("/bookings/").func.view_class is BookingListView
    assert (
        resolve(f"/bookings/{booking.pk}/").func.view_class
        is BookingDetailView
    )
    assert resolve("/bookings/create/").func.view_class is BookingCreateView
    assert (
        resolve(f"/bookings/{booking.pk}/edit/").func.view_class
        is BookingUpdateView
    )
    assert BookingListView.paginate_by == 5
    assert BookingListView.allow_empty is True

    empty_res = authenticated_client.get(
        f"{reverse('bookings:bookings')}?search=несуществующий_прибор_xyz"
    )
    assert empty_res.status_code == 200
    empty_body = empty_res.content.decode("utf-8")
    assert "Бронирования не найдены." in empty_body
    assert "Всего активных бронирований по выбранным условиям: 0" in empty_body

    assert "title" not in DataMixin.extra_context
    assert "page_description" not in DataMixin.extra_context

    csrf_client = client.__class__(enforce_csrf_checks=True)
    csrf_res = csrf_client.post(
        reverse("bookings:booking_create"),
        {"room": booking.room.pk, "booking_date": timezone.localdate()},
    )
    assert csrf_res.status_code == 403


def test_django_admin_pages_and_actions(client, booking, another_user_booking):
    """Проверяет страницы администратора и групповые действия бронирований."""
    auth_user_model = get_user_model()
    admin_user = auth_user_model.objects.create_superuser(
        username="test_admin",
        email="admin@example.com",
        name="Тест Админ",
        password="StrongPassword123!",
    )
    completed = Booking.objects.create(
        room=booking.room,
        user=booking.user,
        booking_date=timezone.localdate() + timedelta(days=10),
        status=Booking.Status.COMPLETED,
    )
    client.force_login(admin_user)

    for admin_url in (
        "/admin/",
        "/admin/rooms/room/",
        f"/admin/rooms/room/{booking.room.pk}/change/",
        "/admin/users/user/",
        f"/admin/users/user/{booking.user.pk}/change/",
        "/admin/bookings/booking/",
        f"/admin/bookings/booking/{booking.pk}/change/",
    ):
        res = client.get(admin_url)
        assert res.status_code == 200

    res_cancel = client.post(
        "/admin/bookings/booking/",
        {
            "action": "cancel_bookings",
            "_selected_action": [
                str(booking.pk),
                str(another_user_booking.pk),
            ],
        },
        follow=True,
    )
    assert res_cancel.status_code == 200
    booking.refresh_from_db()
    assert booking.status == Booking.Status.CANCELLED

    res_restore = client.post(
        "/admin/bookings/booking/",
        {
            "action": "restore_bookings",
            "_selected_action": [str(booking.pk), str(completed.pk)],
        },
        follow=True,
    )
    assert res_restore.status_code == 200
    booking.refresh_from_db()
    completed.refresh_from_db()
    assert booking.status == Booking.Status.ACTIVE
    assert completed.status == Booking.Status.COMPLETED


def test_roomly_operators_group_permissions(client, room):
    """Проверяет права группы Roomly Operators в Django Admin."""
    auth_user_model = get_user_model()
    room_ct = ContentType.objects.get_for_model(Room)
    allowed_perms = Permission.objects.filter(
        content_type=room_ct,
        codename__in=("view_room", "add_room", "change_room"),
    )
    operators_group = Group.objects.create(name="Roomly Operators")
    operators_group.permissions.set(allowed_perms)

    operator_user = auth_user_model.objects.create_user(
        username="roomly_operator",
        email="operator@example.com",
        name="Оператор",
        password="OperatorPassword123!",
        is_staff=True,
        is_superuser=False,
    )
    operator_user.groups.add(operators_group)
    client.force_login(operator_user)

    assert operator_user.has_perm("rooms.view_room")
    assert operator_user.has_perm("rooms.add_room")
    assert operator_user.has_perm("rooms.change_room")
    assert not operator_user.has_perm("rooms.delete_room")

    assert client.get("/admin/rooms/room/").status_code == 200
    assert client.get("/admin/rooms/room/add/").status_code == 200

    change_res = client.get(f"/admin/rooms/room/{room.pk}/change/")
    assert change_res.status_code == 200
    assert (
        f"/admin/rooms/room/{room.pk}/delete/"
        not in change_res.content.decode("utf-8")
    )
    delete_res = client.get(f"/admin/rooms/room/{room.pk}/delete/")
    assert delete_res.status_code == 403


def test_user_sees_only_own_bookings(
    authenticated_client,
    user,
    another_user,
    room,
    another_room,
):
    """Проверяет отображение только двух своих бронирований без чужого."""
    own_1 = Booking.objects.create(
        booking_date=timezone.localdate() + timedelta(days=1),
        room=room,
        user=user,
        status=Booking.Status.ACTIVE,
    )
    own_2 = Booking.objects.create(
        booking_date=timezone.localdate() + timedelta(days=2),
        room=another_room,
        user=user,
        status=Booking.Status.ACTIVE,
    )
    foreign = Booking.objects.create(
        booking_date=timezone.localdate() + timedelta(days=3),
        room=room,
        user=another_user,
        status=Booking.Status.ACTIVE,
    )

    response = authenticated_client.get(reverse("bookings:bookings"))
    assert response.status_code == 200
    bookings = response.context["bookings"]
    booking_ids = [item["id"] for item in bookings]
    assert len(bookings) == 2
    assert own_1.pk in booking_ids
    assert own_2.pk in booking_ids
    assert foreign.pk not in booking_ids


def test_user_cannot_open_another_users_booking(
    authenticated_client,
    booking,
    another_user_booking,
):
    """Проверяет доступ к своему бронированию и 404 для чужого."""
    own_response = authenticated_client.get(
        reverse("bookings:detail", kwargs={"booking_id": booking.pk})
    )
    assert own_response.status_code == 200

    foreign_response = authenticated_client.get(
        reverse(
            "bookings:detail",
            kwargs={"booking_id": another_user_booking.pk},
        )
    )
    assert foreign_response.status_code == 404


def test_user_cannot_edit_another_users_booking(
    authenticated_client,
    another_user_booking,
    another_room,
):
    """Проверяет запрет редактирования чужого бронирования."""
    original_room = another_user_booking.room
    original_date = another_user_booking.booking_date
    original_status = another_user_booking.status
    edit_url = reverse(
        "bookings:booking_update",
        kwargs={"booking_id": another_user_booking.pk},
    )

    get_response = authenticated_client.get(edit_url)
    assert get_response.status_code == 404

    post_response = authenticated_client.post(
        edit_url,
        {
            "room": another_room.pk,
            "booking_date": (original_date + timedelta(days=5)).isoformat(),
            "duration_hours": "2.0",
        },
    )
    assert post_response.status_code == 404

    another_user_booking.refresh_from_db()
    assert another_user_booking.room == original_room
    assert another_user_booking.booking_date == original_date
    assert another_user_booking.status == original_status


def test_user_cannot_cancel_another_users_booking(
    authenticated_client,
    another_user_booking,
):
    """Проверяет запрет отмены чужого бронирования."""
    response = authenticated_client.post(
        reverse(
            "bookings:booking_cancel",
            kwargs={"booking_id": another_user_booking.pk},
        )
    )
    another_user_booking.refresh_from_db()
    assert response.status_code == 404
    assert another_user_booking.status == Booking.Status.ACTIVE


def test_anonymous_user_cannot_open_bookings(client):
    """Проверяет запрет просмотра списка бронирований без авторизации."""
    url = reverse("bookings:bookings")
    response = client.get(url)
    assert response.status_code == 302
    assert response.url.startswith("/users/login/")


def test_anonymous_user_cannot_open_booking_detail(client, booking):
    """Проверяет запрет просмотра бронирования без авторизации."""
    url = reverse("bookings:detail", kwargs={"booking_id": booking.pk})
    response = client.get(url)
    assert response.status_code == 302
    assert response.url.startswith("/users/login/")


def test_anonymous_user_redirected_from_booking_mutations(client, booking):
    """Проверяет редирект анонимного пользователя при изменении и отмене."""
    for url in (
        reverse("bookings:booking_create"),
        reverse("bookings:booking_update", kwargs={"booking_id": booking.pk}),
    ):
        res = client.get(url)
        assert res.status_code == 302
        assert res.url.startswith("/users/login/")

    cancel_res = client.post(
        reverse("bookings:booking_cancel", kwargs={"booking_id": booking.pk})
    )
    assert cancel_res.status_code == 302
    assert cancel_res.url.startswith("/users/login/")


def test_booking_cancel_allowed_http_methods(authenticated_client, booking):
    """Проверяет допустимые HTTP-методы для отмены бронирования."""
    cancel_url = reverse(
        "bookings:booking_cancel",
        kwargs={"booking_id": booking.pk},
    )

    get_response = authenticated_client.get(cancel_url)
    assert get_response.status_code == 405
    booking.refresh_from_db()
    assert booking.status == Booking.Status.ACTIVE

    post_response = authenticated_client.post(cancel_url)
    assert post_response.status_code == 302
    assert post_response.url == reverse("bookings:bookings")
    booking.refresh_from_db()
    assert booking.status == Booking.Status.CANCELLED


def test_cannot_cancel_cancelled_or_completed_booking(
    authenticated_client,
    cancelled_booking,
    completed_booking,
):
    """Проверяет запрет повторной отмены отменённого и завершённого заказа."""
    res_cancelled = authenticated_client.post(
        reverse(
            "bookings:booking_cancel",
            kwargs={"booking_id": cancelled_booking.pk},
        )
    )
    assert res_cancelled.status_code == 404
    cancelled_booking.refresh_from_db()
    assert cancelled_booking.status == Booking.Status.CANCELLED

    res_completed = authenticated_client.post(
        reverse(
            "bookings:booking_cancel",
            kwargs={"booking_id": completed_booking.pk},
        )
    )
    assert res_completed.status_code == 404
    completed_booking.refresh_from_db()
    assert completed_booking.status == Booking.Status.COMPLETED


def test_user_can_update_own_booking_and_preserve_integrity(
    authenticated_client,
    user,
    booking,
    another_room,
):
    """Проверяет редактирование своего бронирования и целостность данных."""
    new_date = booking.booking_date + timedelta(days=4)
    edit_url = reverse(
        "bookings:booking_update",
        kwargs={"booking_id": booking.pk},
    )

    get_edit = authenticated_client.get(edit_url)
    assert get_edit.status_code == 200
    assert f"Редактирование бронирования №{booking.pk}" in (
        get_edit.content.decode("utf-8")
    )

    post_edit = authenticated_client.post(
        edit_url,
        {
            "room": another_room.pk,
            "booking_date": new_date.isoformat(),
            "duration_hours": "3.0",
            "notes": "Обновлённое бронирование",
        },
    )
    assert post_edit.status_code == 302
    assert post_edit.url == reverse("bookings:bookings")

    booking.refresh_from_db()
    assert booking.room == another_room
    assert booking.booking_date == new_date
    assert booking.duration_hours == 3.0
    assert booking.cost == 2400.0
    assert booking.notes == "Обновлённое бронирование"
    assert booking.user == user
    assert Booking.objects.count() == 1
