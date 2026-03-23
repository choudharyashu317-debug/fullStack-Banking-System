from decimal import Decimal

from django.conf import settings
from django.db import models


class BankAccount(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="accounts",
    )
    account_number = models.CharField(max_length=16, unique=True)
    balance = models.DecimalField(max_digits=12, decimal_places=2, default=Decimal("0.00"))
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["user"]),
        ]

    def __str__(self) -> str:
        # Helpful for UI dropdowns: show balance alongside account number.
        return f"{self.account_number} - {self.balance}"


class Transaction(models.Model):
    DEPOSIT = "DEPOSIT"
    WITHDRAW = "WITHDRAW"
    TRANSFER = "TRANSFER"

    TX_TYPE_CHOICES = [
        (DEPOSIT, "Deposit"),
        (WITHDRAW, "Withdraw"),
        (TRANSFER, "Transfer"),
    ]

    tx_type = models.CharField(max_length=10, choices=TX_TYPE_CHOICES)
    from_account = models.ForeignKey(
        BankAccount,
        null=True,
        blank=True,
        related_name="outgoing_transactions",
        on_delete=models.SET_NULL,
    )
    to_account = models.ForeignKey(
        BankAccount,
        null=True,
        blank=True,
        related_name="incoming_transactions",
        on_delete=models.SET_NULL,
    )
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    memo = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.tx_type} {self.amount} on {self.created_at:%Y-%m-%d %H:%M:%S}"
