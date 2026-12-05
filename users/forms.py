from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from .models import User


class LoginForm(AuthenticationForm):
    error_messages = {
        "invalid_login": "Неверное имя пользователя или пароль.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Имя пользователя"
        self.fields["password"].label = "Пароль"


class CustomUserCreationForm(UserCreationForm):
    username = forms.CharField(
        max_length=150,
        label="Логин",
    )
    name = forms.CharField(
        max_length=150,
        label="Имя для отображения",
    )
    email = forms.EmailField(
        required=True,
        label="Электронная почта",
    )

    field_order = [
        "username",
        "name",
        "email",
        "password1",
        "password2",
    ]

    class Meta:
        model = User
        fields = ("username", "name", "email")


class UserProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ("name", "email")
        labels = {
            "name": "Имя для отображения",
            "email": "Электронная почта",
        }
