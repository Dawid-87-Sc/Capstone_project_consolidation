"""
Forms for the news application web interface.
"""
from .models import CustomUser

# accounts/forms.py
from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User, Group

class RegistrationForm(UserCreationForm):
    """
    Complete registration form that allows users to select their role.
    
    All three roles (Reader, Editor, Journalist) can be selected during signup.
    Users will be added to the corresponding group based on their role selection.
    """
    ROLE_READER = 'reader'
    ROLE_EDITOR = 'editor'
    ROLE_JOURNALIST = 'journalist'

    ROLE_CHOICES = [
        (ROLE_READER, 'Reader'),
        (ROLE_EDITOR, 'Editor'),
        (ROLE_JOURNALIST, 'Journalist'),
    ]

    email = forms.EmailField(required=True)

    role = forms.ChoiceField(
        choices=ROLE_CHOICES,
        required=True,
        label="Role"
    )

    class Meta:
        model = CustomUser
        fields = ("username", "email", "password1", "password2", "role")

    def save(self, commit=True):
        user = super().save(commit=False)
        # You can also process email/username here if needed
        if commit:
            user.save()
            role = self.cleaned_data["role"]

            # Map selected role to corresponding Group name
            role_to_group = {
                self.ROLE_READER: "Reader",
                self.ROLE_EDITOR: "Editor",
                self.ROLE_JOURNALIST: "Journalist",
            }

            group_name = role_to_group.get(role)
            if group_name:
                group, created = Group.objects.get_or_create(name=group_name)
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
