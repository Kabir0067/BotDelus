from celery import shared_task
from django.utils import timezone


@shared_task
def expire_subscriptions():
    from .models import Subscription
    from .services import downgrade_to_free

    now = timezone.now()
    count = 0
    expired = Subscription.objects.filter(status=Subscription.Status.TRIALING, trial_ends_at__lte=now)
    expired_paid = Subscription.objects.filter(status=Subscription.Status.ACTIVE, current_period_end__lte=now)
    for sub in list(expired) + list(expired_paid.exclude(plan__code="free")):
        downgrade_to_free(sub)
        count += 1
    return count
