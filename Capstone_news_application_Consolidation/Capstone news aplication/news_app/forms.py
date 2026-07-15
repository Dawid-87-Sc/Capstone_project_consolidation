"""
Forms for the news application web interface.
"""

from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import CustomUser


class ReaderSignUpForm(UserCreationForm):
    """
    Public sign-up form.

    Anyone landing on the site can register, but only as a Reader.
    Editor and Journalist accounts are provisioned by staff via the
    Django admin, since those roles carry write/approval permissions.
    """

    email = forms.EmailField(required=True)

    class Meta:
        model = CustomUser
        fields = ('username', 'email', 'first_name', 'last_name')

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            existing = field.widget.attrs.get('class', '')
            field.widget.attrs['class'] = (existing + ' form-control').strip()

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = 'reader'
        if commit:
            user.save()
        return user
