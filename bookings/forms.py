from django import forms
from django.core.exceptions import ValidationError
from django.utils import timezone

from bookings.models import Booking
from rooms.models import Room


def validate_positive_duration(value):
    if value is None or value <= 0:
        raise ValidationError(
            "Длительность бронирования должна быть больше нуля."
        )
    if value > 12:
        raise ValidationError(
            "Длительность бронирования не может превышать 12 часов."
        )


class BookingFilterForm(forms.Form):
    search = forms.CharField(
        required=False,
        label="Поиск по помещению / прибору",
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Например: Спектрофотометр",
            }
        ),
    )
    date = forms.DateField(
        required=False,
        label="Дата бронирования",
        widget=forms.DateInput(
            attrs={
                "type": "date",
                "class": "form-control",
            }
        ),
        error_messages={
            "invalid": "Укажите корректную дату.",
        },
    )
    status = forms.ChoiceField(
        required=False,
        label="Статус бронирования",
        choices=[
            *Booking.Status.choices,
            ("all", "Все статусы"),
        ],
        widget=forms.Select(
            attrs={"class": "form-select"},
        ),
    )
    room = forms.ModelChoiceField(
        queryset=Room.objects.order_by("name"),
        required=False,
        label="Помещение / прибор",
        empty_label="Все помещения",
        widget=forms.Select(
            attrs={"class": "form-select"},
        ),
    )
    sort = forms.ChoiceField(
        required=False,
        label="Сортировать по",
        choices=[
            ("date", "По дате"),
            ("room", "По помещению / прибору"),
            ("cost", "По стоимости (по убыванию)"),
        ],
        widget=forms.Select(
            attrs={"class": "form-select"},
        ),
    )


class BookingForm(forms.ModelForm):
    duration_hours = forms.FloatField(
        min_value=0.5,
        initial=1.0,
        label="Длительность (часы)",
        help_text="Укажите длительность от 0.5 до 12 часов.",
        validators=[validate_positive_duration],
        widget=forms.NumberInput(
            attrs={
                "class": "form-control",
                "step": "0.5",
                "min": "0.5",
                "max": "12",
            }
        ),
    )

    class Meta:
        model = Booking
        fields = [
            "room",
            "booking_date",
            "duration_hours",
            "notes",
        ]
        labels = {
            "room": "Помещение / оборудование",
            "booking_date": "Дата бронирования",
            "duration_hours": "Длительность (часы)",
            "notes": "Примечание",
        }
        help_texts = {
            "room": "Выберите помещение или оборудование для бронирования.",
            "booking_date": "Укажите дату проведения мероприятия.",
            "notes": "Дополнительные пожелания или цель использования.",
        }
        widgets = {
            "room": forms.Select(
                attrs={"class": "form-select"},
            ),
            "booking_date": forms.DateInput(
                attrs={
                    "type": "date",
                    "class": "form-control",
                },
                format="%Y-%m-%d",
            ),
            "notes": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 3,
                    "cols": 40,
                    "placeholder": "Цель бронирования или комментарий",
                }
            ),
        }

    def clean_booking_date(self):
        booking_date = self.cleaned_data["booking_date"]
        if booking_date < timezone.localdate():
            raise ValidationError(
                "Нельзя создать бронирование на прошедшую дату."
            )
        return booking_date

    def clean(self):
        cleaned_data = super().clean()
        room = cleaned_data.get("room")
        booking_date = cleaned_data.get("booking_date")

        if room and not room.is_ready:
            raise ValidationError(
                f"Ресурс «{room.name}» недоступен: "
                f"{room.check_readiness().lower()}."
            )

        if room and booking_date:
            bookings = Booking.objects.active().filter(
                room=room,
                booking_date=booking_date,
            )
            if self.instance.pk:
                bookings = bookings.exclude(pk=self.instance.pk)
            if bookings.exists():
                raise ValidationError(
                    "Выбранное помещение уже забронировано на эту дату."
                )

        return cleaned_data
