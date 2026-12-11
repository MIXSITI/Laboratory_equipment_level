from datetime import date
from io import BytesIO
from pathlib import Path

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from django.urls import reverse
from PIL import Image

from bookings.models import Booking
from rooms.models import Room


def _make_test_image(name: str = "test.png") -> SimpleUploadedFile:
    buffer = BytesIO()
    image = Image.new("RGB", (10, 10), color=(40, 120, 200))
    image.save(buffer, format="PNG")
    return SimpleUploadedFile(
        name,
        buffer.getvalue(),
        content_type="image/png",
    )


def test_rooms_list_opens(client, db):
    """Проверяет открытие страницы со списком помещений."""
    response = client.get(reverse("rooms:list"))
    assert response.status_code == 200


def test_rooms_list_contains_rooms(client, room):
    """Проверяет передачу помещений в контекст представления."""
    response = client.get(reverse("rooms:list"))
    assert response.status_code == 200
    assert room in response.context["rooms"]


def test_rooms_list_search_sort_and_context_processor(
    client,
    room,
    another_room,
    maintenance_room,
):
    """Проверяет поиск, сортировку и контекстный процессор списка помещений."""
    response = client.get(reverse("rooms:list"))
    assert response.status_code == 200
    assert response.context["site_name"] == "Roomly"
    assert response.context["rooms_count"] == 3
    body = response.content.decode("utf-8")
    assert "Помещения (3)" in body

    res_search = client.get(f"{reverse('rooms:list')}?q=осциллограф")
    assert res_search.status_code == 200
    search_body = res_search.content.decode("utf-8")
    assert another_room.name in search_body
    assert maintenance_room.name not in search_body

    res_cap_query = client.get(f"{reverse('rooms:list')}?q=20")
    assert res_cap_query.status_code == 200
    cap_body = res_cap_query.content.decode("utf-8")
    assert another_room.name in cap_body
    assert room.name not in cap_body

    res_sort_desc = client.get(
        f"{reverse('rooms:list')}?sort=capacity&direction=desc"
    )
    assert res_sort_desc.status_code == 200
    names = [item.name for item in res_sort_desc.context["rooms"]]
    assert names == [
        another_room.name,
        maintenance_room.name,
        room.name,
    ]


def test_room_detail_and_id_redirect(client, room):
    """Проверяет детальную страницу помещения и редирект по ID."""
    response = client.get(room.get_absolute_url())
    assert response.status_code == 200
    body = response.content.decode("utf-8")
    assert room.inventory_number in body
    assert f"<title>Помещение: {room.name} – Roomly</title>" in body

    redirect_response = client.get(
        reverse("rooms:detail_by_id", kwargs={"room_id": room.pk})
    )
    assert redirect_response.status_code == 302
    assert redirect_response.url == room.get_absolute_url()


@override_settings(DEBUG=False)
def test_room_detail_view_not_found(client, db):
    """Проверяет ответ 404 для несуществующего slug помещения."""
    response = client.get(
        reverse("rooms:detail", kwargs={"slug": "nonexistent-slug-999"})
    )
    assert response.status_code == 404
    assert "404 – страница не найдена" in response.content.decode("utf-8")


def test_available_rooms_excludes_active_and_allows_completed(
    client,
    user,
    room,
    another_room,
    maintenance_room,
):
    """Проверяет подбор свободных помещений на дату."""
    target_date = date(2026, 9, 20)
    Booking.objects.create(
        room=another_room,
        user=user,
        booking_date=target_date,
        duration_hours=2.0,
        cost=1600.0,
        status=Booking.Status.ACTIVE,
    )
    Booking.objects.create(
        room=room,
        user=user,
        booking_date=target_date,
        duration_hours=1.5,
        cost=1800.0,
        status=Booking.Status.COMPLETED,
    )

    response = client.get(f"{reverse('rooms:available')}?date=2026-09-20")
    assert response.status_code == 200
    body = response.content.decode("utf-8")
    assert room.name in body
    assert another_room.name not in body
    assert maintenance_room.name not in body


def test_room_create_and_update_with_image(client, db, tmp_path, settings):
    """Проверяет создание, валидацию и обновление помещения с изображением."""
    settings.MEDIA_ROOT = tmp_path

    get_res = client.get(reverse("rooms:create"))
    assert get_res.status_code == 200
    assert 'enctype="multipart/form-data"' in get_res.content.decode("utf-8")

    invalid_res = client.post(
        reverse("rooms:create"),
        {
            "name": "   ",
            "inventory_number": "EQ-999",
            "capacity": "0",
            "required_level": "1",
            "hourly_rate": "500",
            "operational": "on",
        },
    )
    assert invalid_res.status_code == 200
    invalid_body = invalid_res.content.decode("utf-8")
    assert "Обязательное поле." in invalid_body
    assert "Вместимость должна быть не меньше 1." in invalid_body

    uploaded = _make_test_image("lab_room.png")
    create_res = client.post(
        reverse("rooms:create"),
        {
            "name": "Лазерный стенд ЛС-1",
            "inventory_number": "EQ-707",
            "capacity": "12",
            "required_level": "2",
            "hourly_rate": "1500",
            "operational": "on",
            "image": uploaded,
        },
    )
    created_room = Room.objects.get(inventory_number="EQ-707")
    assert create_res.status_code == 302
    assert create_res.url == created_room.get_absolute_url()
    assert bool(created_room.image) is True
    assert (Path(tmp_path) / created_room.image.name).exists()

    detail_res = client.get(created_room.get_absolute_url())
    assert detail_res.status_code == 200
    assert created_room.image.url in detail_res.content.decode("utf-8")

    new_uploaded = _make_test_image("lab_room_v2.png")
    edit_res = client.post(
        reverse("rooms:update", kwargs={"slug": created_room.slug}),
        {
            "name": "Лазерный стенд ЛС-1М",
            "inventory_number": "EQ-707",
            "capacity": "16",
            "required_level": "2",
            "hourly_rate": "1750",
            "operational": "on",
            "image": new_uploaded,
        },
    )
    created_room.refresh_from_db()
    assert edit_res.status_code == 302
    assert edit_res.url == created_room.get_absolute_url()
    assert created_room.capacity == 16
    assert (Path(tmp_path) / created_room.image.name).exists()


def test_room_without_image_displays_fallback_text(client, db):
    """Проверяет отображение заглушки при отсутствии изображения."""
    res = client.post(
        reverse("rooms:create"),
        {
            "name": "Аналитические весы",
            "inventory_number": "EQ-105",
            "capacity": "5",
            "required_level": "1",
            "hourly_rate": "300",
            "operational": "on",
        },
    )
    created_room = Room.objects.get(inventory_number="EQ-105")
    assert res.status_code == 302
    assert res.url == created_room.get_absolute_url()
    detail_res = client.get(created_room.get_absolute_url())
    assert "Изображение не загружено." in detail_res.content.decode("utf-8")


def test_admin_room_image_upload(client, db, tmp_path, settings):
    """Проверяет загрузку изображения помещения через Django Admin."""
    settings.MEDIA_ROOT = tmp_path
    auth_user_model = get_user_model()
    admin_user = auth_user_model.objects.create_superuser(
        username="media_admin",
        email="media_admin@example.com",
        name="Админ Медиа",
        password="StrongPassword123!",
    )
    created_room = Room.objects.create(
        name="Центрифуга СМ-6М",
        inventory_number="EQ-412",
        capacity=8,
        required_level=1,
        hourly_rate=700.0,
    )
    client.force_login(admin_user)
    admin_res = client.post(
        f"/admin/rooms/room/{created_room.pk}/change/",
        {
            "name": created_room.name,
            "inventory_number": created_room.inventory_number,
            "capacity": str(created_room.capacity),
            "required_level": str(created_room.required_level),
            "hourly_rate": str(created_room.hourly_rate),
            "operational": "on",
            "bookings-TOTAL_FORMS": "0",
            "bookings-INITIAL_FORMS": "0",
            "bookings-MIN_NUM_FORMS": "0",
            "bookings-MAX_NUM_FORMS": "1000",
            "image": _make_test_image("admin_room.png"),
        },
        follow=True,
    )
    assert admin_res.status_code == 200
    created_room.refresh_from_db()
    assert bool(created_room.image) is True
    assert (Path(tmp_path) / created_room.image.name).exists()
    detail_res = client.get(created_room.get_absolute_url())
    assert created_room.image.url in detail_res.content.decode("utf-8")
