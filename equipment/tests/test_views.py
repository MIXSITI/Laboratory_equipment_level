from django.test import override_settings
from django.urls import reverse

from rooms.models import Room


def test_equipment_list_view_and_filters(client, db):
    """Проверяет список оборудования и фильтрацию по уровню доступа."""
    Room.objects.create(
        name="Спектрофотометр UV-1800",
        inventory_number="EQ-301",
        capacity=30,
        operational=True,
        under_maintenance=False,
        required_level=2,
        hourly_rate=1200.0,
    )
    Room.objects.create(
        name="Осциллограф DSO-X 2024A",
        inventory_number="EQ-110",
        capacity=25,
        operational=True,
        under_maintenance=False,
        required_level=1,
        hourly_rate=850.0,
    )

    response = client.get(reverse("equipment:equipment_list"))
    assert response.status_code == 200
    body = response.content.decode("utf-8")
    assert "Лабораторное оборудование" in body
    assert "Спектрофотометр UV-1800" in body

    res_level = client.get(f"{reverse('equipment:equipment_list')}?level=1")
    assert res_level.status_code == 200
    level_body = res_level.content.decode("utf-8")
    assert "Осциллограф DSO-X 2024A" in level_body
    assert "Спектрофотометр UV-1800" not in level_body


def test_equipment_detail_view_existing(client, room):
    """Проверяет страницу отдельного оборудования."""
    response = client.get(
        reverse("equipment:equipment_detail", kwargs={"equipment_id": room.pk})
    )
    assert response.status_code == 200
    body = response.content.decode("utf-8")
    assert room.name in body
    assert "Инвентарный номер" in body


@override_settings(DEBUG=False)
def test_equipment_detail_view_not_found(client, db):
    """Проверяет ответ 404 для несуществующего оборудования."""
    response = client.get(
        reverse("equipment:equipment_detail", kwargs={"equipment_id": 99999})
    )
    assert response.status_code == 404
    assert "404 – страница не найдена" in response.content.decode("utf-8")
