from django.contrib import admin

from banking.models import BankAccount, Transaction


@admin.register(BankAccount)
class BankAccountAdmin(admin.ModelAdmin):
    list_display = ("account_number", "user", "balance", "created_at")
    search_fields = ("account_number", "user__username")


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ("tx_type", "from_account", "to_account", "amount", "created_at")
    search_fields = ("memo",)
