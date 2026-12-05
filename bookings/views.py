from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Avg, Count, F, Max, Min, Q, Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from bookings.models import Booking
from roomly.utils import DataMixin
from rooms.models import Room

from .forms import BookingFilterForm, BookingForm


class BookingListView(LoginRequiredMixin, DataMixin, ListView):
    model = Booking
    template_name = "bookings/booking_list.html"
    context_object_name = "bookings"
    allow_empty = True
    title_page = "Список бронирований"
    extra_context = {
        "page_description": "Просмотр и фильтрация активных бронирований",
    }

    def get_queryset(self):
        self.filter_form = BookingFilterForm(
            self.request.GET or None,
            initial={
                "status": Booking.Status.ACTIVE,
                "sort": "date",
            },
        )
        filter_valid = (
            self.filter_form.is_bound and self.filter_form.is_valid()
        )

        booking_date = None
        room_id = None
        role = ""
        status_param = Booking.Status.ACTIVE
        search = ""
        sort = "date"
        self.filter_error = None

        if self.filter_form.is_bound:
            if filter_valid:
                booking_date = self.filter_form.cleaned_data.get("date")
                selected_room = self.filter_form.cleaned_data.get("room")
                room_id = selected_room.pk if selected_room else None
                role = self.filter_form.cleaned_data.get("role") or ""
                status_param = (
                    self.filter_form.cleaned_data.get("status")
                    or Booking.Status.ACTIVE
                )
                search = (
                    self.filter_form.cleaned_data.get("search") or ""
                ).strip()
                sort = self.filter_form.cleaned_data.get("sort") or "date"
            else:
                self.filter_error = (
                    "Проверьте корректность параметров фильтрации."
                )

        if status_param == Booking.Status.CANCELLED:
            bookings_data = Booking.objects.cancelled()
        elif status_param == Booking.Status.COMPLETED:
            bookings_data = Booking.objects.completed()
        elif status_param == "all":
            bookings_data = Booking.objects.all()
        else:
            bookings_data = Booking.objects.active()

        bookings_data = bookings_data.filter(user=self.request.user)

        if filter_valid:
            if booking_date:
                bookings_data = bookings_data.for_date(booking_date)
            if room_id:
                bookings_data = bookings_data.filter(room_id=room_id)
            if role:
                bookings_data = bookings_data.filter(user__role=role)
            if search:
                bookings_data = bookings_data.filter(
                    Q(room__name__icontains=search)
                    | Q(user__name__icontains=search)
                )

        bookings_data = bookings_data.annotate(
            room_name=F("room__name"),
            capacity=F("room__capacity"),
            user_name=F("user__name"),
            user_role=F("user__role"),
        )

        sort_fields = {
            "date": "booking_date",
            "room": "room__name",
            "cost": "-cost",
        }
        sort_field = sort_fields.get(sort, "booking_date")
        bookings_data = bookings_data.order_by(sort_field, "id")

        return bookings_data.values(
            "id",
            "user_id",
            "booking_date",
            "room_name",
            "capacity",
            "user_name",
            "user_role",
            "cost",
            "status",
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        paginator = context.get("paginator")
        context["total_bookings"] = (
            paginator.count if paginator else self.object_list.count()
        )
        context["form"] = self.filter_form
        context["error"] = self.filter_error
        return context


class BookingDetailView(LoginRequiredMixin, DataMixin, DetailView):
    model = Booking
    template_name = "bookings/booking_detail.html"
    context_object_name = "booking"
    pk_url_kwarg = "booking_id"

    def get_queryset(self):
        return Booking.objects.filter(
            user=self.request.user
        ).select_related("room", "user")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        return self.get_mixin_context(
            context,
            title=f"Бронирование № {self.object.pk}",
        )


class BookingCreateView(LoginRequiredMixin, DataMixin, CreateView):
    model = Booking
    form_class = BookingForm
    template_name = "bookings/booking_form.html"
    context_object_name = "booking"
    success_url = reverse_lazy("bookings:bookings")
    title_page = "Создание бронирования"

    def get_initial(self):
        initial = super().get_initial()
        initial["booking_date"] = timezone.localdate()
        return initial

    def form_valid(self, form):
        room = form.cleaned_data["room"]
        booking_date = form.cleaned_data["booking_date"]
        is_booked = Booking.objects.active().filter(
            room=room,
            booking_date=booking_date,
        ).exists()
        if is_booked:
            form.add_error(
                None,
                "Выбранное помещение уже забронировано на эту дату.",
            )
            return self.form_invalid(form)

        form.instance.user = self.request.user
        form.instance.cost = round(
            room.hourly_rate * form.instance.duration_hours,
            2,
        )
        return super().form_valid(form)


class BookingUpdateView(LoginRequiredMixin, DataMixin, UpdateView):
    model = Booking
    form_class = BookingForm
    template_name = "bookings/booking_form.html"
    context_object_name = "booking"
    pk_url_kwarg = "booking_id"
    success_url = reverse_lazy("bookings:bookings")
    title_page = "Редактирование бронирования"

    def get_queryset(self):
        return Booking.objects.active().filter(user=self.request.user)

    def form_valid(self, form):
        room = form.cleaned_data["room"]
        booking_date = form.cleaned_data["booking_date"]
        is_booked = (
            Booking.objects.active()
            .filter(room=room, booking_date=booking_date)
            .exclude(pk=self.object.pk)
            .exists()
        )
        if is_booked:
            form.add_error(
                None,
                "Выбранное помещение уже забронировано на эту дату.",
            )
            return self.form_invalid(form)

        form.instance.cost = round(
            room.hourly_rate * form.instance.duration_hours,
            2,
        )
        return super().form_valid(form)


@login_required
@require_POST
def booking_cancel(request, booking_id: int):
    booking = get_object_or_404(
        Booking.objects.active(),
        pk=booking_id,
        user=request.user,
    )
    booking.cancel()
    return redirect("bookings:bookings")


def statistics(request):
    statistics_data = (
        Room.objects
        .annotate(
            bookings_count=Count(
                "bookings",
                filter=Q(bookings__status=Booking.Status.ACTIVE),
            ),
            room_revenue=Sum(
                "bookings__cost",
                filter=Q(bookings__status=Booking.Status.ACTIVE),
            ),
            room_name=F("name"),
            room_id=F("id"),
        )
        .values(
            "room_id",
            "room_name",
            "bookings_count",
            "room_revenue",
        )
        .order_by("-bookings_count", "name")
    )

    summary = Booking.objects.aggregate(
        total_bookings=Count("id"),
        active_bookings=Count(
            "id",
            filter=Q(status=Booking.Status.ACTIVE),
        ),
        cancelled_bookings=Count(
            "id",
            filter=Q(status=Booking.Status.CANCELLED),
        ),
        completed_bookings=Count(
            "id",
            filter=Q(status=Booking.Status.COMPLETED),
        ),
        total_revenue=Sum(
            "cost",
            filter=Q(status=Booking.Status.ACTIVE),
        ),
        avg_cost=Avg(
            "cost",
            filter=Q(status=Booking.Status.ACTIVE),
        ),
        min_cost=Min(
            "cost",
            filter=Q(status=Booking.Status.ACTIVE),
        ),
        max_cost=Max(
            "cost",
            filter=Q(status=Booking.Status.ACTIVE),
        ),
    )

    return render(
        request,
        "bookings/statistics.html",
        {
            "statistics": statistics_data,
            "summary": summary,
        },
    )
