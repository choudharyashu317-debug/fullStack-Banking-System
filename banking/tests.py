from decimal import Decimal

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.urls import reverse

from banking.models import BankAccount, Transaction


class BankingFlowTests(TestCase):
    def setUp(self):
        self.client = Client()
        self.user1 = User.objects.create_user(username="customer1", password="cust12345")
        self.user2 = User.objects.create_user(username="customer2", password="cust22345")

        self.acc1 = BankAccount.objects.create(user=self.user1, account_number="1111111111111111", balance=Decimal("100.00"))
        self.acc2 = BankAccount.objects.create(user=self.user2, account_number="2222222222222222", balance=Decimal("50.00"))

    def test_deposit_updates_balance_and_creates_transaction(self):
        self.client.force_login(self.user1)
        resp = self.client.post(
            reverse("deposit"),
            {"account": self.acc1.id, "amount": "25.00", "memo": "test-deposit"},
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)

        self.acc1.refresh_from_db()
        self.assertEqual(self.acc1.balance, Decimal("125.00"))

        self.assertTrue(
            Transaction.objects.filter(
                tx_type=Transaction.DEPOSIT,
                to_account=self.acc1,
                amount=Decimal("25.00"),
            ).exists()
        )

    def test_withdraw_updates_balance_and_creates_transaction(self):
        self.client.force_login(self.user1)
        resp = self.client.post(
            reverse("withdraw"),
            {"account": self.acc1.id, "amount": "20.00", "memo": "test-withdraw"},
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)

        self.acc1.refresh_from_db()
        self.assertEqual(self.acc1.balance, Decimal("80.00"))

        self.assertTrue(
            Transaction.objects.filter(
                tx_type=Transaction.WITHDRAW,
                from_account=self.acc1,
                amount=Decimal("20.00"),
            ).exists()
        )

    def test_transfer_moves_money_between_accounts(self):
        self.client.force_login(self.user1)
        resp = self.client.post(
            reverse("transfer"),
            {
                "source_account": self.acc1.id,
                "target_account_number": self.acc2.account_number,
                "amount": "30.00",
                "memo": "test-transfer",
            },
            follow=True,
        )
        self.assertEqual(resp.status_code, 200)

        self.acc1.refresh_from_db()
        self.acc2.refresh_from_db()
        self.assertEqual(self.acc1.balance, Decimal("70.00"))
        self.assertEqual(self.acc2.balance, Decimal("80.00"))

        self.assertTrue(
            Transaction.objects.filter(
                tx_type=Transaction.TRANSFER,
                from_account=self.acc1,
                to_account=self.acc2,
                amount=Decimal("30.00"),
            ).exists()
        )

    def test_logout_redirects_to_login(self):
        self.client.force_login(self.user1)
        resp = self.client.post(reverse("logout"), follow=False)
        self.assertEqual(resp.status_code, 302)
        self.assertIn("/login/", resp["Location"])
