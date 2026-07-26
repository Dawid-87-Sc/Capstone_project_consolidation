"""
Forms for the news application web interface.
"""
from .models import CustomUser


from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import Group


class RegistrationForm(UserCreationForm):
    """
    Registration form for public sign-up.

    Only Readers can sign up via this form. Editor and Journalist accounts
    must be created by staff via Django admin.
    """
    email = forms.EmailField(required=True)

    class Meta:
        model = CustomUser
        fields = ("username", "email", "password1", "password2")

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = 'reader'
        if commit:
            user.save()
            # Add user to Reader group
            group, created = Group.objects.get_or_create(name='Reader')
            user.groups.add(group)
        return user


class ReaderSignUpForm(UserCreationForm):
    """
    Public sign-up form (DEPRECATED - use RegistrationForm instead).

    Anyone landing on the site can register, but only as a Reader.
    Editor and Journalist accounts are provisioned by staff via the
    Django admin, since those roles carry write/approval permissions.

    NOTE: This form is kept for backwards compatibility but is no longer
    the recommended approach. Use RegistrationForm instead to allow users
    to select their role at signup time.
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
