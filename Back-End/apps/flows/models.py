from django.conf import settings
from django.db import models

from apps.common.models import BaseModel


class Flow(BaseModel):
    """Editable draft graph of a bot (React Flow compatible)."""

    bot = models.OneToOneField("bots.Bot", on_delete=models.CASCADE, related_name="flow")
    graph = models.JSONField(default=dict)
    revision = models.PositiveIntegerField(default=1, help_text="Optimistic locking counter")
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                   related_name="+")

    def __str__(self):
        return f"Flow of {self.bot_id} (rev {self.revision})"


class FlowVersion(BaseModel):
    """Immutable published snapshot that the runtime executes."""

    bot = models.ForeignKey("bots.Bot", on_delete=models.CASCADE, related_name="versions")
    number = models.PositiveIntegerField()
    graph = models.JSONField()
    checksum = models.CharField(max_length=64)
    note = models.CharField(max_length=200, blank=True)
    published_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name="+")

    class Meta:
        ordering = ["-number"]
        constraints = [models.UniqueConstraint(fields=["bot", "number"], name="uniq_bot_version")]

    def __str__(self):
        return f"{self.bot_id} v{self.number}"
