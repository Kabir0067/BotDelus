from django.urls import path

from . import views

B = "bots/<uuid:bot_id>/"

urlpatterns = [
    path("flows/node-types/", views.NodeCatalogView.as_view(), name="flow-node-types"),
    path("flows/templates/", views.TemplateListView.as_view(), name="flow-templates"),
    path("flows/templates/<slug:slug>/", views.TemplateDetailView.as_view(), name="flow-template-detail"),
    path(B + "flow/", views.FlowView.as_view(), name="bot-flow"),
    path(B + "flow/validate/", views.FlowValidateView.as_view(), name="bot-flow-validate"),
    path(B + "flow/apply-template/", views.FlowApplyTemplateView.as_view(), name="bot-flow-apply-template"),
    path(B + "publish/", views.PublishView.as_view(), name="bot-publish"),
    path(B + "versions/", views.VersionListView.as_view(), name="bot-versions"),
    path(B + "versions/<int:number>/", views.VersionDetailView.as_view(), name="bot-version-detail"),
    path(B + "versions/<int:number>/restore/", views.VersionRestoreView.as_view(), name="bot-version-restore"),
]
