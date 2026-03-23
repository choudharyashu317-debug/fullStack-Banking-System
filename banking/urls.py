from django.urls import path

from banking import views


urlpatterns = [
    path("", views.home, name="home"),
    path("register/", views.register, name="register"),
    path("login/", views.login_view, name="login"),
    path("logout/", views.logout_view, name="logout"),

    path("dashboard/", views.dashboard, name="dashboard"),
    path("account/create/", views.create_account, name="account_create"),
    path("account/<int:account_id>/transactions/", views.account_transactions, name="account_transactions"),
    path("audit/", views.audit, name="audit"),
    path("deposit/", views.deposit, name="deposit"),
    path("withdraw/", views.withdraw, name="withdraw"),
    path("transfer/", views.transfer, name="transfer"),
]

