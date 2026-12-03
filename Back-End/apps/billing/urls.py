from django.urls import path

from . import payment_views, views

urlpatterns = [
    path("billing/plans/", views.PlanListView.as_view(), name="billing-plans"),
    path("billing/subscription/", views.SubscriptionView.as_view(), name="billing-subscription"),
    path("billing/upgrade-request/", views.UpgradeRequestView.as_view(), name="billing-upgrade-request"),
    path("billing/payment-methods/", payment_views.PaymentMethodsView.as_view(), name="billing-payment-methods"),
    path("billing/checkout/", payment_views.CheckoutView.as_view(), name="billing-checkout"),
    path("billing/invoices/", payment_views.InvoiceListView.as_view(), name="billing-invoices"),
    path("billing/invoices/<uuid:invoice_id>/", payment_views.InvoiceDetailView.as_view(), name="billing-invoice"),
    path("billing/invoices/<uuid:invoice_id>/receipt/", payment_views.InvoiceReceiptView.as_view(),
         name="billing-invoice-receipt"),
    path("billing/invoices/<uuid:invoice_id>/cancel/", payment_views.InvoiceCancelView.as_view(),
         name="billing-invoice-cancel"),
    path("staff/invoices/", payment_views.StaffInvoiceListView.as_view(), name="staff-invoices"),
    path("staff/invoices/<uuid:invoice_id>/review/", payment_views.StaffInvoiceReviewView.as_view(),
         name="staff-invoice-review"),
    path("staff/invoices/<uuid:invoice_id>/receipt/", payment_views.StaffInvoiceReceiptView.as_view(),
         name="staff-invoice-receipt"),
]
