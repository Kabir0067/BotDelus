from django.db import models

METRICS = ("messages_in", "messages_out", "ai_replies", "new_contacts", "conversations", "leads", "handoffs", "payments",
           "unanswered")


class DailyStat(models.Model):
    """Pre-aggregated per-bot daily counters (O(1) writes, fast dashboards)."""

    bot = models.ForeignKey("bots.Bot", on_delete=models.CASCADE, related_name="daily_stats")
    workspace = models.ForeignKey("workspaces.Workspace", on_delete=models.CASCADE, related_name="daily_stats")
    date = models.DateField()
    messages_in = models.PositiveIntegerField(default=0)
    messages_out = models.PositiveIntegerField(default=0)
    ai_replies = models.PositiveIntegerField(default=0)
    new_contacts = models.PositiveIntegerField(default=0)
    conversations = models.PositiveIntegerField(default=0)
    leads = models.PositiveIntegerField(default=0)
    handoffs = models.PositiveIntegerField(default=0)
    unanswered = models.PositiveIntegerField(default=0)
    payments = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-date"]
        constraints = [models.UniqueConstraint(fields=["bot", "date"], name="uniq_bot_daily_stat")]
        indexes = [models.Index(fields=["workspace", "date"])]

    def __str__(self):
        return f"{self.bot_id} {self.date}"
