from django.urls import path

from . import views

urlpatterns = [
    path("integrations/", views.IntegrationListView.as_view(), name="integrations"),
    path("integrations/catalog/", views.CatalogView.as_view(), name="integrations-catalog"),
    path("integrations/google/authorize-url/", views.GoogleAuthorizeView.as_view(), name="integrations-google-url"),
    path("integrations/google/connect/", views.GoogleConnectView.as_view(), name="integrations-google-connect"),
    path("integrations/<uuid:integration_id>/", views.IntegrationDetailView.as_view(), name="integration"),
    path("integrations/<uuid:integration_id>/test/", views.IntegrationTestView.as_view(), name="integration-test"),
    path("integrations/<uuid:integration_id>/deliveries/", views.DeliveryListView.as_view(),
         name="integration-deliveries"),
]
