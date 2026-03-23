from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User

from banking.models import BankAccount


class RegisterForm(UserCreationForm):
    email = forms.EmailField(required=False)

    class Meta:
        model = User
        fields = ("username", "email", "password1", "password2")


class DepositForm(forms.Form):
    account = forms.ModelChoiceField(queryset=BankAccount.objects.none())
    amount = forms.DecimalField(min_value=0.01, max_digits=12, decimal_places=2)
    memo = forms.CharField(required=False, max_length=255)


class WithdrawForm(forms.Form):
    account = forms.ModelChoiceField(queryset=BankAccount.objects.none())
    amount = forms.DecimalField(min_value=0.01, max_digits=12, decimal_places=2)
    memo = forms.CharField(required=False, max_length=255)


class TransferForm(forms.Form):
    source_account = forms.ModelChoiceField(queryset=BankAccount.objects.none())
    target_account_number = forms.CharField(max_length=16)
    amount = forms.DecimalField(min_value=0.01, max_digits=12, decimal_places=2)
    memo = forms.CharField(required=False, max_length=255)

