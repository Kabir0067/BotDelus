from django.urls import path

from . import views

urlpatterns = [
    path("wallet/", views.WalletView.as_view(), name="wallet"),
    path("wallet/transactions/", views.TransactionListView.as_view(), name="wallet-transactions"),
    path("wallet/convert/", views.ConvertView.as_view(), name="wallet-convert"),
    path("wallet/topups/", views.TopUpListCreateView.as_view(), name="wallet-topups"),
]
