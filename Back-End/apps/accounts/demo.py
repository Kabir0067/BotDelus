"""One-click demo: a workspace full of realistic, live-looking data (bots, contacts, chats, leads, orders, 30-day stats).

Used by `POST /auth/demo/` (when DEMO_MODE_ENABLED) and by `manage.py seed_demo --email ...` to prepare a
presentation account. Everything created is ordinary data — the demo user can edit, test and publish freely.
"""
from __future__ import annotations

import logging
import random
import uuid
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from apps.common.i18n import L, localized

logger = logging.getLogger("botdelus.demo")

DEMO_DOMAIN = "demo.botdelus.app"

FIRST_NAMES = {
    "ru": ["Алишер", "Мадина", "Фаррух", "Нигина", "Рустам", "Зарина", "Дилшод", "Сабина", "Тимур", "Камила", "Анна",
           "Иван", "Мария", "Сергей", "Елена", "Шахзод", "Малика", "Бахтиёр", "Лола", "Азиз"],
    "en": ["Alex", "Emma", "Liam", "Olivia", "Noah", "Ava", "Ethan", "Mia", "Lucas", "Sophia", "Mason", "Isabella",
           "James", "Amelia", "Leo", "Harper", "Daniel", "Ella", "Ryan", "Grace"],
}
BOTS = [
    {"template": "restaurant", "name": L("Aroma Coffee", "Кофейня «Арома»"), "weight": 1.0, "payments": True,
     "questions": [L("Are you open now?", "Вы сейчас открыты?"), L("Do you deliver?", "Есть доставка?"),
                   L("Can I book a table for 4?", "Можно забронировать столик на 4?"), L("Do you have vegan milk?", "Есть растительное молоко?"),
                   L("How much is a cappuccino?", "Сколько стоит капучино?")],
     "lead_title": L("Table booking", "Бронь столика")},
    {"template": "beauty-salon", "name": L("Lumière Beauty", "Салон «Люмьер»"), "weight": 0.75, "payments": False,
     "questions": [L("Is there a slot on Saturday?", "Есть окно в субботу?"), L("How much is coloring?", "Сколько стоит окрашивание?"),
                   L("Do you do manicure?", "Делаете маникюр?"), L("Where are you located?", "Где вы находитесь?")],
     "lead_title": L("Booking", "Запись")},
    {"template": "auto-service", "name": L("AutoPro Service", "Автосервис «АвтоПро»"), "weight": 0.55, "payments": False,
     "questions": [L("Strange noise when braking", "Странный шум при торможении"), L("How much is an oil change?", "Сколько стоит замена масла?"),
                   L("Can I come today?", "Можно приехать сегодня?"), L("Do you change tires?", "Меняете шины?")],
     "lead_title": L("Repair booking", "Запись на ремонт")},
]
BOT_REPLIES = [L("Sure! Let me help you with that 🙂", "Конечно! Сейчас помогу 🙂"),
               L("Great choice! Here are the details 👇", "Отличный выбор! Вот подробности 👇"),
               L("Done ✅ We'll contact you shortly.", "Готово ✅ Мы скоро с вами свяжемся.")]
LEAD_STATUSES = ["new"] * 4 + ["in_progress"] * 3 + ["won"] * 3 + ["lost"]
CHANNELS = ["telegram"] * 6 + ["web"] * 3 + ["whatsapp"]


def _aware(day_offset: int, rng: random.Random):
    """A realistic timestamp `day_offset` days ago, mostly during business hours."""
    hour = rng.choices(range(24), weights=[1, 1, 1, 1, 1, 1, 2, 4, 6, 8, 9, 10, 11, 10, 9, 9, 10, 11, 12, 11, 9, 6, 3, 2])[0]
    moment = timezone.now() - timedelta(days=day_offset)
    return moment.replace(hour=hour, minute=rng.randint(0, 59), second=rng.randint(0, 59), microsecond=0)


def _daily_stats(bot, workspace, weight: float, payments: bool, days: int, rng: random.Random):
    from apps.analytics.models import DailyStat

    today = timezone.localdate()
    rows = []
    for offset in range(days, -1, -1):
        date = today - timedelta(days=offset)
        growth = 0.55 + 0.45 * (days - offset) / max(days, 1)
        weekend = 1.18 if date.weekday() >= 5 else 1.0
        incoming = max(5, int(120 * weight * growth * weekend * rng.uniform(0.8, 1.2)))
        outgoing = int(incoming * rng.uniform(1.25, 1.45))
        conversations = max(2, int(incoming * rng.uniform(0.22, 0.3)))
        rows.append(DailyStat(
            bot=bot, workspace=workspace, date=date, messages_in=incoming, messages_out=outgoing,
            ai_replies=int(outgoing * rng.uniform(0.38, 0.52)), new_contacts=max(1, int(incoming * rng.uniform(0.09, 0.14))),
            conversations=conversations, leads=max(0, int(conversations * rng.uniform(0.14, 0.24))),
            handoffs=rng.randint(0, 3), unanswered=int(incoming * rng.uniform(0.02, 0.05)),
            payments=rng.randint(1, 6) if payments else 0,
        ))
    DailyStat.objects.filter(bot=bot, date__gte=today - timedelta(days=days)).delete()
    DailyStat.objects.bulk_create(rows)


def _people(bot, language: str, weight: float, days: int, rng: random.Random, spec: dict):
    from apps.bots.models import Contact, Lead
    from apps.runtime.models import Conversation, Message, Order

    names = FIRST_NAMES[language]
    count = int(70 * weight) + rng.randint(10, 30)
    contacts, conversations, messages, leads, orders = [], [], [], [], []
    for index in range(count):
        offset = int(rng.triangular(0, days, 2))
        seen = _aware(offset, rng)
        channel = rng.choice(CHANNELS)
        contacts.append(Contact(
            bot=bot, channel=channel, external_id=f"demo{rng.randint(10**8, 10**9)}{index}",
            first_name=rng.choice(names), username=f"user{rng.randint(1000, 99999)}" if channel == "telegram" else "",
            language_code=language, phone=f"+992 9{rng.randint(0, 9)} {rng.randint(100, 999)} {rng.randint(10, 99)} {rng.randint(10, 99)}"
            if rng.random() < 0.55 else "", tags=rng.sample(["vip", "new", "promo", "repeat"], k=rng.randint(0, 2)),
            first_seen_at=seen, last_seen_at=seen + timedelta(minutes=rng.randint(2, 50)), messages_count=rng.randint(3, 14),
        ))
    Contact.objects.bulk_create(contacts)
    question_texts = [localized(q, language) for q in spec["questions"]]
    replies = [localized(r, language) for r in BOT_REPLIES]
    for contact in contacts:
        handoff = rng.random() < 0.04
        conversations.append(Conversation(
            bot=bot, contact=contact, channel=contact.channel, chat_id=contact.external_id,
            status="handoff" if handoff else "active", needs_human=handoff, message_count=0,
            last_message_at=contact.last_seen_at, created_at=contact.first_seen_at,
        ))
    Conversation.objects.bulk_create(conversations)
    for conversation in conversations:
        moment = conversation.created_at
        turns = rng.randint(1, 3)
        for turn in range(turns):
            text = "/start" if turn == 0 else rng.choice(question_texts)
            messages.append(Message(conversation=conversation, bot=bot, direction="in", sender="user", text=text, created_at=moment))
            moment += timedelta(seconds=rng.randint(2, 6))
            messages.append(Message(conversation=conversation, bot=bot, direction="out", sender="bot", text=rng.choice(replies),
                                    ai_generated=turn > 0 and rng.random() < 0.6, created_at=moment))
            moment += timedelta(minutes=rng.randint(1, 8))
        if conversation.needs_human:
            messages.append(Message(conversation=conversation, bot=bot, direction="in", sender="user", created_at=moment,
                                    text=localized(L("I'd like to talk to a manager, please", "Хочу поговорить с менеджером, пожалуйста"), language)))
        conversation.message_count = turns * 2 + int(conversation.needs_human)
        conversation.last_message_at = moment
        if rng.random() < 0.3:
            leads.append(Lead(bot=bot, contact=conversation.contact, channel=conversation.channel,
                              title=localized(spec["lead_title"], language), status=rng.choice(LEAD_STATUSES),
                              data={"name": conversation.contact.first_name, "phone": conversation.contact.phone or "+992 90 000 00 00"},
                              created_at=moment))
        if spec["payments"] and rng.random() < 0.12:
            amount = rng.choice([150, 250, 400])
            orders.append(Order(bot=bot, contact=conversation.contact, conversation=conversation, channel="telegram",
                                title=localized(L("Coffee to go", "Кофе с собой"), language), amount=Decimal(amount), currency="XTR",
                                minor_amount=amount, payload=uuid.uuid4().hex, status="paid", provider="telegram_stars",
                                paid_at=moment, created_at=moment))
    Message.objects.bulk_create(messages, batch_size=500)
    Conversation.objects.bulk_update(conversations, ["message_count", "last_message_at"])
    Lead.objects.bulk_create(leads)
    Order.objects.bulk_create(orders)
    return len(contacts), len(leads)


@transaction.atomic
def seed_workspace(workspace, user, language: str, *, days: int = 30, seed: int | None = None) -> list:
    """Create three published demo bots with a month of realistic activity."""
    from apps.bots.services import create_from_template
    from apps.common.exceptions import AppError
    from apps.flows.services import publish
    from apps.notifications.services import notify

    rng = random.Random(seed)
    bots = []
    for spec in BOTS:
        try:
            bot = create_from_template(workspace, user, slug=spec["template"], language=language,
                                       name=localized(spec["name"], language))
        except AppError as exc:  # plan limit reached on a real account
            logger.info("Demo bot %s skipped: %s", spec["template"], exc.key)
            continue
        publish(bot, user, language=language)
        bot.last_activity_at = timezone.now()
        bot.save(update_fields=["last_activity_at", "updated_at"])
        _daily_stats(bot, workspace, spec["weight"], spec["payments"], days * 2, rng)  # previous period → real growth %
        _people(bot, language, spec["weight"], days, rng, spec)
        bots.append(bot)
    if bots:
        _usage(workspace, bots)
        notify(user, kind="handoff", workspace=workspace,
               title=L("A customer is waiting for an operator", "Клиент ждёт оператора"),
               body=L("Open Inbox to reply", "Откройте «Входящие», чтобы ответить"))
        notify(user, kind="lead", workspace=workspace, title=L("New lead received 🎯", "Новая заявка 🎯"),
               body=L("Check Contacts → Leads", "Смотрите «Контакты» → «Заявки»"))
    return bots


def _usage(workspace, bots) -> None:
    """Make the plan usage bars match the activity shown in the charts (current month)."""
    from django.db.models import Sum

    from apps.analytics.models import DailyStat
    from apps.billing.services import increment

    month_start = timezone.localdate().replace(day=1)
    totals = DailyStat.objects.filter(bot__in=bots, date__gte=month_start).aggregate(
        messages=Sum("messages_in"), ai=Sum("ai_replies"))
    if totals["messages"]:
        increment(workspace, "messages", int(totals["messages"]))
    if totals["ai"]:
        increment(workspace, "ai_requests", int(totals["ai"]))


def cleanup_expired(limit: int = 50) -> int:
    from .models import User

    cutoff = timezone.now() - timedelta(hours=settings.DEMO_TTL_HOURS)
    expired = list(User.objects.filter(email__endswith=f"@{DEMO_DOMAIN}", date_joined__lt=cutoff).values_list("pk", flat=True)[:limit])
    if not expired:
        return 0
    from apps.workspaces.models import Workspace

    Workspace.objects.filter(memberships__user_id__in=expired).delete()
    User.objects.filter(pk__in=expired).delete()
    return len(expired)


def create_demo_account(language: str):
    from apps.workspaces.services import ensure_personal_workspace

    from .models import User

    try:
        cleanup_expired()
    except Exception:  # pragma: no cover - cleanup must never block a demo
        logger.exception("Demo cleanup failed")
    user = User.objects.create_user(email=f"demo-{uuid.uuid4().hex[:12]}@{DEMO_DOMAIN}", password=None,
                                    email_verified=True, first_name="Demo" if language == "en" else "Демо",
                                    language=language)
    workspace = ensure_personal_workspace(user)
    workspace.name = "BotDelus Demo"
    workspace.save(update_fields=["name", "updated_at"])
    seed_workspace(workspace, user, language)
    return user
