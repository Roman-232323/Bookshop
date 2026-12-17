from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from config.forms import BootstrapFormMixin

from .models import User


class LoginForm(BootstrapFormMixin, AuthenticationForm):
    pass


class BirthDateMixin:
    def clean_birth_date(self):
        from django.utils import timezone

        birth_date = self.cleaned_data["birth_date"]
        if birth_date and birth_date > timezone.localdate():
            raise forms.ValidationError("Дата рождения не может быть в будущем.")
        return birth_date


class ProfileForm(BirthDateMixin, BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = User
        fields = ("first_name", "last_name", "birth_date")
        widgets = {
            "birth_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")
        }
        help_texts = {"birth_date": "Для заказа книг 18+ укажите дату рождения."}


class SignUpForm(BirthDateMixin, BootstrapFormMixin, UserCreationForm):
    email = forms.EmailField(label="Электронная почта")

    class Meta(UserCreationForm.Meta):
        model = User
        fields = ("username", "first_name", "last_name", "email", "birth_date")
        widgets = ProfileForm.Meta.widgets
        help_texts = ProfileForm.Meta.help_texts
