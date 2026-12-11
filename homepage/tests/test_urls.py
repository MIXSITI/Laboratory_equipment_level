from django.urls import reverse


def test_homepage_url():
    """Проверяет URL главной страницы."""
    assert reverse("homepage:index") == "/"
