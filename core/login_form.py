from django import forms
from django.contrib.auth.forms import AuthenticationForm

ROLE_ACCOUNTS = [
    ("manager", "Manager"),
    ("pharmacist", "Pharmacist"),
    ("receptionist", "Receptionist"),
]


class RoleLoginForm(AuthenticationForm):
    username = forms.ChoiceField(label="Role", choices=ROLE_ACCOUNTS)

    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "Incorrect password for this role.",
    }