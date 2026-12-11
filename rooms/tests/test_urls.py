from django.urls import reverse


def test_rooms_list_url():
    """Проверяет URL списка помещений."""
    assert reverse("rooms:list") == "/rooms/"


def test_rooms_create_url():
    """Проверяет URL создания помещения."""
    assert reverse("rooms:create") == "/rooms/create/"


def test_rooms_available_url():
    """Проверяет URL поиска свободных помещений."""
    assert reverse("rooms:available") == "/rooms/available/"


def test_room_detail_url(room):
    """Проверяет URL детальной страницы помещения."""
    assert (
        reverse("rooms:detail", kwargs={"slug": room.slug})
        == f"/rooms/{room.slug}/"
    )


def test_room_update_url(room):
    """Проверяет URL редактирования помещения."""
    assert (
        reverse("rooms:update", kwargs={"slug": room.slug})
        == f"/rooms/{room.slug}/edit/"
    )
