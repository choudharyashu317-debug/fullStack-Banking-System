import random
import string

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.db import transaction
from django.db.models import Q, Sum
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from banking.forms import DepositForm, RegisterForm, TransferForm, WithdrawForm
from banking.models import BankAccount, Transaction


def _user_is_staff_role(user) -> bool:
    # Enterprise-style: teller/admin can operate on any account.
    # Customer users can operate only on their own accounts.
    return user.groups.filter(name__in=["teller", "admin"]).exists()


def _visible_accounts(user):
    qs = BankAccount.objects.select_related("user").order_by("-created_at")
    if _user_is_staff_role(user):
        return qs
    return qs.filter(user=user)


def _can_operate_account(user, account: BankAccount) -> bool:
    return _user_is_staff_role(user) or account.user_id == user.id


def home(request: HttpRequest) -> HttpResponse:
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "banking/home.html")


def _generate_account_number() -> str:
    # 16-digit numeric account number.
    # Keep retrying in the extremely unlikely case of collision.
    for _ in range(50):
        candidate = "".join(random.choices(string.digits, k=16))
        if not BankAccount.objects.filter(account_number=candidate).exists():
            return candidate
    raise RuntimeError("Could not generate a unique account number.")


@login_required
def dashboard(request: HttpRequest) -> HttpResponse:
    accounts = _visible_accounts(request.user)
    role_names = list(request.user.groups.values_list("name", flat=True))
    total_balance = accounts.aggregate(total=Sum("balance"))["total"] or 0
    return render(request, "banking/dashboard.html", {"accounts": accounts, "role_names": role_names})


@login_required
def create_account(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        account_number = _generate_account_number()
        BankAccount.objects.create(user=request.user, account_number=account_number, balance=0)
        messages.success(request, "Account created successfully.")
        return redirect("dashboard")
    return redirect("dashboard")


def register(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Registration successful.")
            return redirect("dashboard")
    else:
        form = RegisterForm()
    return render(request, "banking/register.html", {"form": form})


login_view = LoginView.as_view(template_name="banking/login.html", redirect_authenticated_user=True)


def logout_view(request: HttpRequest) -> HttpResponse:
    # LogoutView expects POST when used via template links. Using an explicit view
    # makes logout work reliably with both GET and POST.
    logout(request)
    messages.success(request, "Logged out successfully.")
    return redirect("login")


@login_required
def deposit(request: HttpRequest) -> HttpResponse:
    if not _user_is_staff_role(request.user) and not BankAccount.objects.filter(user=request.user).exists():
        messages.error(request, "Create your account first from the dashboard.")
        return redirect("dashboard")

    form = DepositForm(request.POST or None)
    form.fields["account"].queryset = _visible_accounts(request.user)

    if request.method == "POST" and form.is_valid():
        account = form.cleaned_data["account"]
        amount = form.cleaned_data["amount"]
        memo = form.cleaned_data.get("memo", "")
        if amount <= 0:
            messages.error(request, "Deposit amount must be greater than 0.")
            return render(request, "banking/deposit.html", {"form": form})

        # Lock the row and update atomically.
        with transaction.atomic():
            locked_account = BankAccount.objects.select_for_update().get(pk=account.pk)
            if not _can_operate_account(request.user, locked_account):
                messages.error(request, "You are not allowed to deposit into this account.")
                return render(request, "banking/deposit.html", {"form": form})
            locked_account.balance = locked_account.balance + amount
            locked_account.save(update_fields=["balance"])
            Transaction.objects.create(
                tx_type=Transaction.DEPOSIT,
                from_account=None,
                to_account=locked_account,
                amount=amount,
                memo=memo,
            )

        messages.success(request, "Deposit successful.")
        return redirect("dashboard")

    return render(request, "banking/deposit.html", {"form": form})


@login_required
def withdraw(request: HttpRequest) -> HttpResponse:
    if not _user_is_staff_role(request.user) and not BankAccount.objects.filter(user=request.user).exists():
        messages.error(request, "Create your account first from the dashboard.")
        return redirect("dashboard")

    form = WithdrawForm(request.POST or None)
    form.fields["account"].queryset = _visible_accounts(request.user)

    if request.method == "POST" and form.is_valid():
        account = form.cleaned_data["account"]
        amount = form.cleaned_data["amount"]
        memo = form.cleaned_data.get("memo", "")
        if amount <= 0:
            messages.error(request, "Withdrawal amount must be greater than 0.")
            return render(request, "banking/withdraw.html", {"form": form})

        with transaction.atomic():
            locked_account = BankAccount.objects.select_for_update().get(pk=account.pk)
            if not _can_operate_account(request.user, locked_account):
                messages.error(request, "You are not allowed to withdraw from this account.")
                return render(request, "banking/withdraw.html", {"form": form})
            if locked_account.balance < amount:
                messages.error(request, "Insufficient balance.")
                return render(request, "banking/withdraw.html", {"form": form})

            locked_account.balance = locked_account.balance - amount
            locked_account.save(update_fields=["balance"])
            Transaction.objects.create(
                tx_type=Transaction.WITHDRAW,
                from_account=locked_account,
                to_account=None,
                amount=amount,
                memo=memo,
            )

        messages.success(request, "Withdrawal successful.")
        return redirect("dashboard")

    return render(request, "banking/withdraw.html", {"form": form})


@login_required
def transfer(request: HttpRequest) -> HttpResponse:
    if not _user_is_staff_role(request.user) and not BankAccount.objects.filter(user=request.user).exists():
        messages.error(request, "Create your account first from the dashboard.")
        return redirect("dashboard")

    form = TransferForm(request.POST or None)
    form.fields["source_account"].queryset = _visible_accounts(request.user)

    if request.method == "POST" and form.is_valid():
        source_account = form.cleaned_data["source_account"]
        target_account_number = form.cleaned_data["target_account_number"].strip()
        amount = form.cleaned_data["amount"]
        memo = form.cleaned_data.get("memo", "")

        with transaction.atomic():
            if amount <= 0:
                messages.error(request, "Transfer amount must be greater than 0.")
                return render(request, "banking/transfer.html", {"form": form})

            # Find target first (no lock), then lock both accounts in a stable order
            # to reduce chance of deadlocks.
            target = BankAccount.objects.filter(account_number=target_account_number).first()
            if target is None:
                messages.error(request, "Target account number not found.")
                return render(request, "banking/transfer.html", {"form": form})

            if target.pk == source_account.pk:
                messages.error(request, "Cannot transfer to the same account.")
                return render(request, "banking/transfer.html", {"form": form})

            pks = sorted([source_account.pk, target.pk])
            locked = {}
            for pk in pks:
                locked[pk] = BankAccount.objects.select_for_update().get(pk=pk)

            locked_source = locked[source_account.pk]
            locked_target = locked[target.pk]

            if not _can_operate_account(request.user, locked_source):
                messages.error(request, "You are not allowed to transfer from this account.")
                return render(request, "banking/transfer.html", {"form": form})

            if locked_source.balance < amount:
                messages.error(request, "Insufficient balance for transfer.")
                return render(request, "banking/transfer.html", {"form": form})

            locked_source.balance = locked_source.balance - amount
            locked_target.balance = locked_target.balance + amount
            locked_source.save(update_fields=["balance"])
            locked_target.save(update_fields=["balance"])

            Transaction.objects.create(
                tx_type=Transaction.TRANSFER,
                from_account=locked_source,
                to_account=locked_target,
                amount=amount,
                memo=memo,
            )

        messages.success(request, "Transfer successful.")
        return redirect("dashboard")

    return render(request, "banking/transfer.html", {"form": form})


@login_required
def account_transactions(request: HttpRequest, account_id: int) -> HttpResponse:
    if _user_is_staff_role(request.user):
        account = get_object_or_404(BankAccount, pk=account_id)
    else:
        account = get_object_or_404(BankAccount, pk=account_id, user=request.user)

    tx_type = request.GET.get("tx_type", "")
    base_qs = Transaction.objects.filter(Q(from_account=account) | Q(to_account=account)).order_by("-created_at")
    if tx_type in [Transaction.DEPOSIT, Transaction.WITHDRAW, Transaction.TRANSFER]:
        base_qs = base_qs.filter(tx_type=tx_type)
    return render(
        request,
        "banking/account_transactions.html",
        {
            "account": account,
            "transactions": base_qs,
            "tx_type": tx_type,
        },
    )


@login_required
def audit(request: HttpRequest) -> HttpResponse:
    if not _user_is_staff_role(request.user):
        messages.error(request, "You are not allowed to access audit.")
        return redirect("dashboard")

    tx_type = request.GET.get("tx_type", "")
    memo = request.GET.get("memo", "").strip()

    txs = (
        Transaction.objects.select_related("from_account__user", "to_account__user")
        .all()
        .order_by("-created_at")
    )

    if tx_type in [Transaction.DEPOSIT, Transaction.WITHDRAW, Transaction.TRANSFER]:
        txs = txs.filter(tx_type=tx_type)

    if memo:
        txs = txs.filter(memo__icontains=memo)

    # Totals for header stats
    totals = txs.aggregate(
        deposit_total=Sum("amount", filter=Q(tx_type=Transaction.DEPOSIT)),
        withdraw_total=Sum("amount", filter=Q(tx_type=Transaction.WITHDRAW)),
        transfer_total=Sum("amount", filter=Q(tx_type=Transaction.TRANSFER)),
    )

    return render(
        request,
        "banking/audit.html",
        {
            "transactions": txs,
            "tx_type": tx_type,
            "memo": memo,
            "totals": totals,
        },
    )
