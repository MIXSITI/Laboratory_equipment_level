from django.test import override_settings
from django.urls import reverse


def test_homepage_opens(client, db):
    """Проверяет успешное открытие главной страницы."""
    response = client.get(reverse("homepage:index"))
    assert response.status_code == 200


def test_homepage_uses_correct_template(client, db):
    """Проверяет использование шаблона главной страницы."""
    response = client.get(reverse("homepage:index"))
    assert response.status_code == 200
    assert "homepage/index.html" in [
        template.name for template in response.templates
    ]


def test_homepage_status_and_content(client, booking):
    """Проверяет содержимое главной страницы и отображение объектов."""
    response = client.get(reverse("homepage:index"))
    assert response.status_code == 200
    content = response.content.decode("utf-8")
    assert "Лабораторное оборудование" in content
    assert "/equipment/" in content
    assert "/bookings/" in content
    assert booking.room.name in content


@override_settings(DEBUG=False)
def test_custom_404_handler(client, db):
    """Проверяет пользовательскую страницу 404 при DEBUG=False."""
    response = client.get("/unknown-route/")
    assert response.status_code == 404
    assert "404 – страница не найдена" in response.content.decode("utf-8")
