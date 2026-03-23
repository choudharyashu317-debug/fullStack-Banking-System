from decimal import Decimal

from django.contrib.auth.models import Group, User
from django.core.management.base import BaseCommand
from django.db import transaction as dj_transaction

from banking.models import BankAccount, Transaction


class Command(BaseCommand):
    help = "Seed demo roles, users, accounts, and sample transactions."

    def handle(self, *args, **options):
        # Roles (Groups)
        customer_group, _ = Group.objects.get_or_create(name="customer")
        teller_group, _ = Group.objects.get_or_create(name="teller")
        admin_group, _ = Group.objects.get_or_create(name="admin")

        # Users
        customer_user, _ = User.objects.get_or_create(username="customer1", defaults={"is_active": True})
        customer_user.set_password("cust12345")
        customer_user.save(update_fields=["password"])
        customer_user.groups.set([customer_group])

        teller_user, _ = User.objects.get_or_create(username="teller1", defaults={"is_active": True})
        teller_user.set_password("teller12345")
        teller_user.save(update_fields=["password"])
        teller_user.groups.set([teller_group])

        admin_user, _ = User.objects.get_or_create(username="admin1", defaults={"is_active": True})
        admin_user.set_password("admin12345")
        admin_user.save(update_fields=["password"])
        admin_user.groups.set([admin_group])

        # Accounts
        cust_acc1, _ = BankAccount.objects.get_or_create(
            user=customer_user, account_number="1000000000000001", defaults={"balance": Decimal("0.00")}
        )
        cust_acc2, _ = BankAccount.objects.get_or_create(
            user=customer_user, account_number="1000000000000002", defaults={"balance": Decimal("0.00")}
        )
        teller_acc, _ = BankAccount.objects.get_or_create(
            user=teller_user, account_number="2000000000000001", defaults={"balance": Decimal("0.00")}
        )

        # Reset balances for consistent demo runs
        dj_accounts = [cust_acc1, cust_acc2, teller_acc]
        for acc in dj_accounts:
            acc.balance = Decimal("0.00")
            acc.save(update_fields=["balance"])

        # Remove existing demo transactions for these accounts
        Transaction.objects.filter(from_account__in=dj_accounts).delete()
        Transaction.objects.filter(to_account__in=dj_accounts).delete()

        # Create a consistent audit trail
        with dj_transaction.atomic():
            # Deposit 1000 into cust_acc1
            cust_acc1.balance += Decimal("1000.00")
            cust_acc1.save(update_fields=["balance"])
            Transaction.objects.create(
                tx_type=Transaction.DEPOSIT,
                from_account=None,
                to_account=cust_acc1,
                amount=Decimal("1000.00"),
                memo="demo deposit",
            )

            # Withdraw 120 from cust_acc1
            cust_acc1.balance -= Decimal("120.00")
            cust_acc1.save(update_fields=["balance"])
            Transaction.objects.create(
                tx_type=Transaction.WITHDRAW,
                from_account=cust_acc1,
                to_account=None,
                amount=Decimal("120.00"),
                memo="demo withdraw",
            )

            # Transfer 200 from cust_acc1 -> cust_acc2
            cust_acc1.balance -= Decimal("200.00")
            cust_acc2.balance += Decimal("200.00")
            cust_acc1.save(update_fields=["balance"])
            cust_acc2.save(update_fields=["balance"])
            Transaction.objects.create(
                tx_type=Transaction.TRANSFER,
                from_account=cust_acc1,
                to_account=cust_acc2,
                amount=Decimal("200.00"),
                memo="demo transfer",
            )

            # Give teller account 500
            teller_acc.balance += Decimal("500.00")
            teller_acc.save(update_fields=["balance"])
            Transaction.objects.create(
                tx_type=Transaction.DEPOSIT,
                from_account=None,
                to_account=teller_acc,
                amount=Decimal("500.00"),
                memo="teller demo deposit",
            )

        self.stdout.write(self.style.SUCCESS("Seeded demo roles/users/accounts/transactions successfully."))

