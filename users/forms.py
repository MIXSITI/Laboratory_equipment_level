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

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "name", "email")
        labels = {
            "username": "Логин",
            "name": "Имя для отображения",
            "email": "Электронная почта",
        }

    def clean_email(self):
        email = self.cleaned_data["email"].strip()
        if User.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError(
                "Этот адрес электронной почты уже используется."
            )
        return email

    def clean(self):
        cleaned_data = super().clean()
        username = cleaned_data.get("username")
        password2 = cleaned_data.get("password2")
        if username and password2 and username.lower() == password2.lower():
            self.add_error(
                "password2",
                "Пароль не должен совпадать с именем пользователя.",
            )
        return cleaned_data


class UserProfileForm(forms.ModelForm):
    email = forms.EmailField(
        required=True,
        label="Электронная почта",
    )

    class Meta:
        model = User
        fields = ("name", "email")
        labels = {
            "name": "Имя для отображения",
            "email": "Электронная почта",
        }

    def clean_email(self):
        email = self.cleaned_data["email"].strip()
        if (
            User.objects.filter(email__iexact=email)
            .exclude(pk=self.instance.pk)
            .exists()
        ):
            raise forms.ValidationError(
                "Этот адрес электронной почты уже используется."
            )
        return email
