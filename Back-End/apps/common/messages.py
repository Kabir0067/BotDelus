"""Central multilingual message catalogue (English / Russian / Tajik).

Every user-facing text of the API lives here, so all languages stay complete and
consistent. Use `t("key", language, **params)`.
"""
from __future__ import annotations

import logging

from apps.common.i18n import normalize_language

logger = logging.getLogger("botdelus.i18n")

MESSAGES: dict[str, tuple[str, str, str]] = {
    # ------------------------------------------------------------------ common
    "common.error": (
        "Something went wrong.",
        "Что-то пошло не так.",
        "Хатогие рух дод.",
    ),
    "common.server_error": (
        "Internal error. We are already looking into it — please try again later.",
        "Внутренняя ошибка. Мы уже разбираемся — попробуйте позже.",
        "Хатои дохилӣ. Мо аллакай онро баррасӣ дорем — баъдтар дубора кӯшиш кунед.",
    ),
    "common.not_found": (
        "Not found.",
        "Не найдено.",
        "Ёфт нашуд.",
    ),
    "common.permission_denied": (
        "You don't have permission to do this.",
        "У вас нет прав на это действие.",
        "Шумо барои ин амал иҷозат надоред.",
    ),
    "common.method_not_allowed": (
        "This method is not allowed.",
        "Этот метод не поддерживается.",
        "Ин усул дастгирӣ намешавад.",
    ),
    "common.unsupported_media_type": (
        "Unsupported content type.",
        "Неподдерживаемый тип содержимого.",
        "Навъи муҳтаво дастгирӣ намешавад.",
    ),
    "common.parse_error": (
        "Malformed request body.",
        "Некорректное тело запроса.",
        "Қисми дархост нодуруст аст.",
    ),
    "common.not_acceptable": (
        "Requested response format is not available.",
        "Запрошенный формат ответа недоступен.",
        "Формати дархостшудаи посух дастрас нест.",
    ),
    "common.validation_error": (
        "Please check the entered data.",
        "Проверьте введённые данные.",
        "Лутфан маълумоти воридшударо санҷед.",
    ),
    "common.rate_limited": (
        "Too many requests. Try again in {seconds} s.",
        "Слишком много запросов. Повторите через {seconds} с.",
        "Дархостҳо хеле зиёданд. Пас аз {seconds} сония дубора кӯшиш кунед.",
    ),
    "common.invalid_url": (
        "Enter a valid http(s) link.",
        "Укажите корректную ссылку http(s).",
        "Пайванди дурусти http(s)-ро ворид намоед.",
    ),
    "common.private_url": (
        "Links to private or local networks are not allowed.",
        "Ссылки на внутренние или локальные сети запрещены.",
        "Пайвандҳо ба шабакаҳои дохилӣ ё маҳаллӣ манъ аст.",
    ),
    "common.too_many_redirects": (
        "Too many redirects.",
        "Слишком много перенаправлений.",
        "Бозравониҳо (redirects) хеле зиёданд.",
    ),
    "common.deleted": (
        "Deleted.",
        "Удалено.",
        "Нест карда шуд.",
    ),
    # ------------------------------------------------------------------ auth
    "auth.not_authenticated": (
        "Please sign in to continue.",
        "Войдите, чтобы продолжить.",
        "Барои идома додан ворид шавед.",
    ),
    "auth.token_invalid": (
        "Your session has expired. Please sign in again.",
        "Сессия истекла. Пожалуйста, войдите снова.",
        "Муҳлати сессия ба охир расид. Лутфан дубора ворид шавед.",
    ),
    "auth.refresh_invalid": (
        "Your session has expired. Please sign in again.",
        "Сессия истекла. Пожалуйста, войдите снова.",
        "Муҳлати сессия ба охир расид. Лутфан дубора ворид шавед.",
    ),
    "auth.email_taken": (
        "An account with this e-mail already exists.",
        "Аккаунт с такой почтой уже существует.",
        "Ҳисоб бо ин почта аллакай мавҷуд аст.",
    ),
    "auth.already_verified": (
        "This e-mail is already confirmed. You can sign in.",
        "Эта почта уже подтверждена. Вы можете войти.",
        "Ин почта аллакай тасдиқ шудааст. Метавонед ворид шавед.",
    ),
    "auth.account_locked": (
        "Too many failed attempts. Try again in {minutes} minutes or reset your password.",
        "Слишком много неудачных попыток. Попробуйте через {minutes} минут или сбросьте пароль.",
        "Кӯшишҳои номуваффақ хеле зиёданд. Пас аз {minutes} дақиқа кӯшиш кунед ё паролро барқарор намоед.",
    ),
    "auth.use_google": (
        "This account was created with Google. Sign in with Google or set a password via “Forgot password”.",
        "Этот аккаунт создан через Google. Войдите через Google или задайте пароль через «Забыли пароль».",
        "Ин ҳисоб тавассути Google сохта шудааст. Бо Google ворид шавед ё тавассути «Паролро фаромӯш кардам» парол гузоред.",
    ),
    "auth.invalid_credentials": (
        "Incorrect e-mail or password.",
        "Неверная почта или пароль.",
        "Почта ё парол нодуруст аст.",
    ),
    "auth.email_not_verified": (
        "Please confirm your e-mail. We have sent you a new code.",
        "Подтвердите почту. Мы отправили вам новый код.",
        "Лутфан почтаи худро тасдиқ намоед. Мо ба шумо рамзи нав фиристодем.",
    ),
    "auth.account_disabled": (
        "This account is disabled.",
        "Этот аккаунт отключён.",
        "Ин ҳисоб ғайрифаъол карда шудааст.",
    ),
    "auth.reset_token_invalid": (
        "The reset link or code is invalid or expired. Request a new code.",
        "Ссылка или код сброса недействительны или устарели. Запросите новый код.",
        "Пайванд ё рамзи барқарорсозӣ нодуруст ё кӯҳна шудааст. Рамзи нав дархост кунед.",
    ),
    "auth.wrong_password": (
        "The current password is incorrect.",
        "Текущий пароль указан неверно.",
        "Пароли ҷорӣ нодуруст аст.",
    ),
    "auth.same_password": (
        "The new password must differ from the current one.",
        "Новый пароль должен отличаться от текущего.",
        "Пароли нав бояд аз пароли ҷорӣ фарқ кунад.",
    ),
    "auth.same_email": (
        "This is already your e-mail.",
        "Это уже ваша почта.",
        "Ин аллакай почтаи шумост.",
    ),
    "auth.passwords_mismatch": (
        "Passwords do not match.",
        "Пароли не совпадают.",
        "Паролҳо мувофиқат намекунанд.",
    ),
    "auth.confirm_required": (
        "Please confirm this action.",
        "Подтвердите это действие.",
        "Лутфан ин амалро тасдиқ намоед.",
    ),
    "auth.registered_check_email": (
        "Account created! We sent a 6-digit code to your e-mail.",
        "Аккаунт создан! Мы отправили 6-значный код на вашу почту.",
        "Ҳисоб сохта шуд! Мо рамзи 6-рақамаро ба почтаи шумо фиристодем.",
    ),
    "auth.registered": (
        "Account created. Welcome to BotDelus!",
        "Аккаунт создан. Добро пожаловать в BotDelus!",
        "Ҳисоб сохта шуд. Ба BotDelus хуш омадед!",
    ),
    "auth.logged_out": (
        "You have been signed out.",
        "Вы вышли из аккаунта.",
        "Шумо аз ҳисоб баромадед.",
    ),
    "auth.logged_out_all": (
        "You have been signed out on all devices.",
        "Вы вышли из аккаунта на всех устройствах.",
        "Шумо дар ҳама дастгоҳҳо аз ҳисоб баромадед.",
    ),
    "auth.reset_code_sent": (
        "If an account with this e-mail exists, we have sent a reset code.",
        "Если аккаунт с такой почтой существует, мы отправили код для сброса.",
        "Агар ҳисоб бо ин почта вуҷуд дошта бошад, мо рамзи барқарорсозиро фиристодем.",
    ),
    "auth.password_changed": (
        "Password changed. Other devices were signed out.",
        "Пароль изменён. На других устройствах выполнен выход.",
        "Парол иваз карда шуд. Дар дастгоҳҳои дигар баромад иҷро шуд.",
    ),
    "auth.account_deleted": (
        "Your account has been deleted.",
        "Ваш аккаунт удалён.",
        "Ҳисоби шумо нест карда шуд.",
    ),
    "auth.email_changed": (
        "E-mail changed successfully.",
        "Почта успешно изменена.",
        "Почта бо муваффақият иваз карда шуд.",
    ),
    # ------------------------------------------------------------------ otp & e-mail
    "otp.sent": (
        "We sent a new code to your e-mail.",
        "Мы отправили новый код на вашу почту.",
        "Мо рамзи навро ба почтаи шумо фиристодем.",
    ),
    "otp.cooldown": (
        "Please wait {seconds} s before requesting a new code.",
        "Подождите {seconds} с, прежде чем запросить новый код.",
        "Пеш аз дархости рамзи нав {seconds} сония интизор шавед.",
    ),
    "otp.too_many": (
        "Too many codes requested. Try again in an hour.",
        "Слишком много запросов кода. Попробуйте через час.",
        "Дархости рамз хеле зиёд аст. Пас аз як соат кӯшиш кунед.",
    ),
    "otp.invalid": (
        "The code is invalid. Request a new one.",
        "Код недействителен. Запросите новый.",
        "Рамз нодуруст аст. Рамзи нав дархост кунед.",
    ),
    "otp.expired": (
        "The code has expired. Request a new one.",
        "Срок действия кода истёк. Запросите новый.",
        "Муҳлати рамз гузашт. Рамзи нав дархост кунед.",
    ),
    "otp.attempts_exceeded": (
        "Too many wrong attempts. Request a new code.",
        "Слишком много неверных попыток. Запросите новый код.",
        "Кӯшишҳои нодуруст хеле зиёданд. Рамзи нав дархост кунед.",
    ),
    "otp.incorrect": (
        "Incorrect code. Attempts left: {remaining}.",
        "Неверный код. Осталось попыток: {remaining}.",
        "Рамз нодуруст аст. Кӯшишҳои боқимонда: {remaining}.",
    ),
    "otp.invalid_purpose": (
        "Unknown code purpose.",
        "Неизвестное назначение кода.",
        "Мақсади рамз номаълум аст.",
    ),
    "email.delivery_failed": (
        "We couldn't send the e-mail right now. Please try again in a minute.",
        "Не удалось отправить письмо. Попробуйте через минуту.",
        "Мактубро ҳозир фиристода нашуд. Пас аз як дақиқа дубора кӯшиш кунед.",
    ),
    # ------------------------------------------------------------------ google
    "google.not_configured": (
        "Google sign-in is not configured yet.",
        "Вход через Google ещё не настроен.",
        "Воридшавӣ тавассути Google ҳанӯз танзим нашудааст.",
    ),
    "google.no_email": (
        "Your Google account did not share an e-mail address.",
        "Ваш Google-аккаунт не предоставил адрес почты.",
        "Ҳисоби Google-и шумо суроғаи почтаро надод.",
    ),
    "google.email_not_verified": (
        "Your Google e-mail is not verified.",
        "Почта вашего Google-аккаунта не подтверждена.",
        "Почтаи ҳисоби Google-и шумо тасдиқ нашудааст.",
    ),
    "google.invalid_token": (
        "Google sign-in failed or expired. Please try again.",
        "Вход через Google не удался или устарел. Попробуйте снова.",
        "Воридшавӣ тавассути Google ноком шуд ё муҳлаташ гузашт. Дубора кӯшиш кунед.",
    ),
    "google.invalid_code": (
        "Google authorization code is invalid or expired.",
        "Код авторизации Google недействителен или устарел.",
        "Рамзи иҷозати Google нодуруст ё кӯҳна шудааст.",
    ),
    "google.unavailable": (
        "Google is not responding. Please try again.",
        "Google не отвечает. Попробуйте снова.",
        "Google посух намедиҳад. Дубора кӯшиш кунед.",
    ),
    "google.account_conflict": (
        "This e-mail is linked to a different Google account.",
        "Эта почта привязана к другому Google-аккаунту.",
        "Ин почта ба дигар ҳисоби Google пайваст шудааст.",
    ),
    "google.missing_credential": (
        "Send a Google credential, code or access token.",
        "Передайте credential, code или access_token от Google.",
        "Аз Google credential, code ё access_token-ро фиристед.",
    ),
    "google.invalid_state": (
        "Security check failed. Please start the Google sign-in again.",
        "Проверка безопасности не пройдена. Начните вход через Google заново.",
        "Санҷиши амният нагузашт. Воридшавӣ тавассути Google-ро аз нав оғоз кунед.",
    ),
    # ------------------------------------------------------------------ workspaces
    "workspace.not_found": (
        "Workspace not found or you are not a member.",
        "Рабочее пространство не найдено или вы не его участник.",
        "Фазои корӣ ёфт нашуд ё шумо узви он нестед.",
    ),
    "workspace.insufficient_role": (
        "This action requires the “{role}” role or higher.",
        "Для этого действия нужна роль «{role}» или выше.",
        "Барои ин амал нақши «{role}» ё баландтар лозим аст.",
    ),
    "workspace.cannot_invite_owner": (
        "You can't invite someone as an owner. Transfer ownership instead.",
        "Нельзя пригласить владельца. Используйте передачу владения.",
        "Ҳамчун соҳиб даъват кардан мумкин нест. Ба ҷои ин моликиятро интиқол диҳед.",
    ),
    "workspace.already_member": (
        "This person is already a member.",
        "Этот человек уже в команде.",
        "Ин шахс аллакай дар даста аст.",
    ),
    "workspace.already_invited": (
        "An invitation has already been sent.",
        "Приглашение уже отправлено.",
        "Даъватнома аллакай фиристода шудааст.",
    ),
    "workspace.invitation_invalid": (
        "The invitation is invalid or was revoked.",
        "Приглашение недействительно или отозвано.",
        "Даъватнома нодуруст аст ё бекор шудааст.",
    ),
    "workspace.invitation_expired": (
        "The invitation has expired. Ask for a new one.",
        "Срок приглашения истёк. Попросите новое.",
        "Муҳлати даъватнома гузашт. Навашро пурсед.",
    ),
    "workspace.invitation_wrong_email": (
        "This invitation was sent to {email}. Sign in with that e-mail.",
        "Приглашение отправлено на {email}. Войдите с этой почтой.",
        "Даъватнома ба {email} фиристода шудааст. Бо ҳамон почта ворид шавед.",
    ),
    "workspace.owner_role_locked": (
        "The owner's role can't be changed here. Use ownership transfer.",
        "Роль владельца здесь изменить нельзя. Используйте передачу владения.",
        "Нақши соҳибро дар ин ҷо иваз кардан мумкин нест. Аз интиқоли моликият истифода баред.",
    ),
    "workspace.owner_cannot_leave": (
        "The owner can't leave the workspace. Transfer ownership first.",
        "Владелец не может покинуть пространство. Сначала передайте владение.",
        "Соҳиб наметавонад фазоро тарк кунад. Аввал моликиятро интиқол диҳед.",
    ),
    "workspace.last_workspace": (
        "You can't delete your only workspace.",
        "Нельзя удалить единственное рабочее пространство.",
        "Ягона фазои кориро нест кардан мумкин нест.",
    ),
    # ------------------------------------------------------------------ billing
    "billing.feature_unavailable": (
        "“{feature}” is not included in your plan. Upgrade to unlock it.",
        "«{feature}» не входит в ваш тариф. Повысьте тариф, чтобы открыть эту функцию.",
        "«{feature}» дар тарофаи шумо нест. Барои кушодан тарофаро баланд бардоред.",
    ),
    "billing.limit_reached": (
        "Your plan limit is reached: {limit} {resource}. Upgrade to continue.",
        "Достигнут лимит тарифа: {limit} {resource}. Повысьте тариф, чтобы продолжить.",
        "Маҳдудияти тарофа пур шуд: {limit} {resource}. Барои идома тарофаро баланд бардоред.",
    ),
    "billing.upgrade_requested": (
        "Thank you! Our team will contact you shortly.",
        "Спасибо! Наша команда скоро свяжется с вами.",
        "Ташаккур! Дастаи мо ба наздикӣ бо шумо тамос мегирад.",
    ),
    "billing.plan_not_found": (
        "Plan not found.",
        "Тариф не найден.",
        "Тарофа ёфт нашуд.",
    ),
    # ------------------------------------------------------------------ ai & wallet & agent
    "ai.daily_limit": (
        "You have used today's {limit} AI requests. The limit resets tomorrow.",
        "Вы использовали дневной лимит в {limit} AI-запросов. Лимит обновится завтра.",
        "Шумо маҳдудияти рӯзонаи {limit} дархости AI-ро истифода бурдед. Лимит пагоҳ нав мешавад.",
    ),
    "ai.unavailable": (
        "BotDelus AI is temporarily overloaded. Please try again in a minute.",
        "BotDelus AI временно перегружен. Попробуйте через минуту.",
        "BotDelus AI муваққатан сербор аст. Пас аз як дақиқа кӯшиш кунед.",
    ),
    "ai.not_configured": (
        "BotDelus AI is not configured yet (no Groq/OpenRouter/Gemini keys).",
        "BotDelus AI ещё не настроен (нет ключей Groq/OpenRouter/Gemini).",
        "BotDelus AI ҳанӯз танзим нашудааст (калидҳои Groq/OpenRouter/Gemini нест).",
    ),
    "ai.model_required": (
        "Choose a model for this key.",
        "Выберите модель для этого ключа.",
        "Барои ин калид моделро интихоб кунед.",
    ),
    "ai.credential_unreadable": (
        "The saved key can't be read. Please enter it again.",
        "Сохранённый ключ не читается. Введите его заново.",
        "Калиди захирашуда хонда намешавад. Онро аз нав ворид кунед.",
    ),
    "ai.provider_unreachable": (
        "The AI provider is not responding.",
        "AI-провайдер не отвечает.",
        "Провайдери AI посух намедиҳад.",
    ),
    "ai.credential_invalid": (
        "The provider rejected the key: {detail}",
        "Провайдер отклонил ключ: {detail}",
        "Провайдер калидро рад кард: {detail}",
    ),
    "ai.credential_required": (
        "Select one of your AI keys.",
        "Выберите один из ваших AI-ключей.",
        "Яке аз калидҳои AI-и худро интихоб кунед.",
    ),
    "ai.idea_not_found": (
        "Idea not found.",
        "Идея не найдена.",
        "Идея ёфт нашуд.",
    ),
    "wallet.insufficient_funds": (
        "Not enough money on the balance.",
        "Недостаточно средств на балансе.",
        "Дар тавозун маблағ кофӣ нест.",
    ),
    "wallet.insufficient_coins": (
        "Not enough coins.",
        "Недостаточно коинов.",
        "Тангаҳо (coins) кофӣ нестанд.",
    ),
    "wallet.convert_minimum": (
        "Convert at least {min} coins.",
        "Минимум для обмена — {min} коинов.",
        "Ҳадди ақали мубодила — {min} танга.",
    ),
    "wallet.topup_amount": (
        "Amount must be between {min} and {max}.",
        "Сумма должна быть от {min} до {max}.",
        "Маблағ бояд аз {min} то {max} бошад.",
    ),
    "wallet.receipt_type": (
        "Upload a photo/screenshot (JPG, PNG, WEBP) or a PDF receipt.",
        "Загрузите фото/скриншот (JPG, PNG, WEBP) или PDF-чек.",
        "Акс/скриншот (JPG, PNG, WEBP) ё чеки PDF боргузорӣ кунед.",
    ),
    "wallet.receipt_size": (
        "The receipt file is larger than 10 MB.",
        "Файл чека больше 10 МБ.",
        "Андозаи файли чек аз 10 МБ зиёд аст.",
    ),
    "wallet.receipt_duplicate": (
        "This receipt has already been uploaded.",
        "Этот чек уже был загружен.",
        "Ин чек аллакай боргузорӣ шудааст.",
    ),
    "wallet.too_many_pending": (
        "You already have top-ups being checked — please wait for them.",
        "У вас уже есть пополнения на проверке — дождитесь их решения.",
        "Шумо аллакай пуркуниҳои дар ҳоли санҷиш доред — лутфан интизор шавед.",
    ),
    "demo.disabled": (
        "The demo is not available on this server.",
        "Демо-режим на этом сервере выключен.",
        "Реҷаи демо дар ин сервер хомӯш аст.",
    ),
    "agent.not_found": (
        "Agent conversation not found.",
        "Диалог с агентом не найден.",
        "Гуфтугӯ бо агент ёфт нашуд.",
    ),
    "agent.empty_message": (
        "Write a message or send a token.",
        "Напишите сообщение или отправьте токен.",
        "Паём нависед ё токен фиристед.",
    ),
    "agent.bot_required": (
        "First let me build the bot — tell me about your business.",
        "Сначала я соберу бота — расскажите о вашем бизнесе.",
        "Аввал бигзоред ботро созам — дар бораи тиҷорататон нақл кунед.",
    ),
    "agent.spec_missing": (
        "This bot wasn't designed by the agent. Say “rebuild the bot” and I'll redesign it, or edit it in the builder.",
        "Этот бот собран не агентом. Скажите «пересобери бота» — и я спроектирую его заново, или правьте в конструкторе.",
        "Ин бот тавассути агент сохта нашудааст. Бигӯед «ботро аз нав соз» — ман аз нав месозам, ё дар конструктор таҳрир кунед.",
    ),
    "agent.payment_token_invalid": (
        "The payment provider token looks invalid. Copy it again from @BotFather → Payments.",
        "Токен платёжного провайдера выглядит неверным. Скопируйте его снова в @BotFather → Payments.",
        "Токени провайдери пардохт нодуруст менамояд. Аз @BotFather → Payments дубора нусха гиред.",
    ),
    # ------------------------------------------------------------------ bots & telegram & knowledge
    "bots.not_found": (
        "Bot not found.",
        "Бот не найден.",
        "Бот ёфт нашуд.",
    ),
    "bots.not_published": (
        "Publish the bot first.",
        "Сначала опубликуйте бота.",
        "Аввал ботро нашр (Publish) кунед.",
    ),
    "bots.widget_unavailable": (
        "This chat is not available.",
        "Этот чат недоступен.",
        "Ин чат дастрас нест.",
    ),
    "telegram.invalid_token": (
        "The Telegram token is invalid. Copy it again from @BotFather.",
        "Токен Telegram недействителен. Скопируйте его заново у @BotFather.",
        "Токени Telegram нодуруст аст. Аз @BotFather дубора нусха гиред.",
    ),
    "telegram.already_connected": (
        "This Telegram bot is already connected to another BotDelus bot.",
        "Этот Telegram-бот уже подключён к другому боту BotDelus.",
        "Ин боти Telegram аллакай ба дигар боти BotDelus пайваст шудааст.",
    ),
    "telegram.not_connected": (
        "Connect Telegram first.",
        "Сначала подключите Telegram.",
        "Аввал Telegram-ро пайваст кунед.",
    ),
    "telegram.command_invalid": (
        "Command /{command}: use 1–32 lowercase latin letters, digits or _.",
        "Команда /{command}: только 1–32 строчные латинские буквы, цифры или _.",
        "Фармони /{command}: танҳо 1–32 ҳарфи хурди лотинӣ, рақам ё _ истифода баред.",
    ),
    "telegram.command_description": (
        "Add a description for /{command}.",
        "Добавьте описание для /{command}.",
        "Барои /{command} тавсиф илова кунед.",
    ),
    "telegram.send_failed": (
        "Telegram did not accept the message: {detail}",
        "Telegram не принял сообщение: {detail}",
        "Telegram паёмро қабул накард: {detail}",
    ),
    "knowledge.unsupported_file": (
        "Supported files: PDF, DOCX, TXT, MD, CSV, JSON, HTML.",
        "Поддерживаемые файлы: PDF, DOCX, TXT, MD, CSV, JSON, HTML.",
        "Файлҳои дастгиришаванда: PDF, DOCX, TXT, MD, CSV, JSON, HTML.",
    ),
    "knowledge.file_too_large": (
        "The file is larger than {mb} MB.",
        "Файл больше {mb} МБ.",
        "Файл аз {mb} МБ калон аст.",
    ),
    "knowledge.extract_failed": (
        "We couldn't read text from this file.",
        "Не удалось извлечь текст из файла.",
        "Матнро аз ин файл хонда нашуд.",
    ),
    "knowledge.empty_content": (
        "No text was found in the file.",
        "В файле не найден текст.",
        "Дар ин файл матн ёфт нашуд.",
    ),
    # ------------------------------------------------------------------ flows (service level)
    "flows.template_not_found": (
        "Template not found.",
        "Шаблон не найден.",
        "Қолаб (шаблон) ёфт нашуд.",
    ),
    "flows.too_large": (
        "The flow is too large.",
        "Сценарий слишком большой.",
        "Сенария хеле калон аст.",
    ),
    "flows.conflict": (
        "The flow was changed in another tab. Reload to get the latest version.",
        "Сценарий изменён в другой вкладке. Обновите страницу, чтобы получить последнюю версию.",
        "Сенария дар равзанаи дигар тағйир ёфт. Саҳифаро нав кунед, то нусхаи охиринро бигиред.",
    ),
    "flows.invalid": (
        "The flow has errors. Fix the highlighted blocks and publish again.",
        "В сценарии есть ошибки. Исправьте отмеченные блоки и опубликуйте снова.",
        "Дар сенария хатогиҳо ҳастанд. Блокҳои ишорашударо ислоҳ карда, дубора нашр кунед.",
    ),
    "flows.restored": (
        "Version {number} restored to the draft. Publish to make it live.",
        "Версия {number} восстановлена в черновик. Опубликуйте, чтобы она заработала.",
        "Нусхаи {number} ба сиёҳнавис барқарор шуд. Барои фаъол шудан онро нашр кунед.",
    ),
    # ------------------------------------------------------------------ flow validator
    "flow.invalid_structure": (
        "The flow must contain “nodes” and “edges” lists.",
        "Сценарий должен содержать списки «nodes» и «edges».",
        "Сенария бояд рӯйхатҳои «nodes» ва «edges» дошта бошад.",
    ),
    "flow.too_many_nodes": (
        "Too many blocks (max {limit}).",
        "Слишком много блоков (максимум {limit}).",
        "Блокҳо хеле зиёданд (ҳадди аксар {limit}).",
    ),
    "flow.too_many_edges": (
        "Too many connections (max {limit}).",
        "Слишком много связей (максимум {limit}).",
        "Пайвандҳо хеле зиёданд (ҳадди аксар {limit}).",
    ),
    "flow.node_without_id": (
        "A block has no id.",
        "У блока нет идентификатора.",
        "Блок идентификатор (id) надорад.",
    ),
    "flow.duplicate_node_id": (
        "Two blocks have the same id.",
        "У двух блоков одинаковый идентификатор.",
        "Ду блок идентификатори якхела доранд.",
    ),
    "flow.unknown_node_type": (
        "Unknown block type “{type}”.",
        "Неизвестный тип блока «{type}».",
        "Навъи номаълуми блок «{type}».",
    ),
    "flow.no_start": (
        "Add a Start block.",
        "Добавьте блок «Старт».",
        "Блоки «Оғоз» (Start)-ро илова кунед.",
    ),
    "flow.multiple_starts": (
        "Only one Start block is allowed.",
        "Допускается только один блок «Старт».",
        "Танҳо як блоки «Оғоз» иҷозат дода мешавад.",
    ),
    "flow.start_not_connected": (
        "Connect the Start block to the first message.",
        "Соедините блок «Старт» с первым сообщением.",
        "Блоки «Оғоз»-ро бо паёми аввал пайваст кунед.",
    ),
    "flow.edge_unknown_node": (
        "A connection points to a block that doesn't exist.",
        "Связь указывает на несуществующий блок.",
        "Пайванд ба блоке ишора мекунад, ки вуҷуд надорад.",
    ),
    "flow.edge_from_terminal": (
        "This block ends the conversation; its outgoing connection is ignored.",
        "Этот блок завершает диалог — исходящая связь игнорируется.",
        "Ин блок гуфтугӯро анҷом медиҳад — пайванди баромад ба назар гирифта намешавад.",
    ),
    "flow.invalid_handle": (
        "Invalid connection output “{handle}”.",
        "Неверный выход связи «{handle}».",
        "Баромади нодурусти пайванд «{handle}».",
    ),
    "flow.unreachable": (
        "This block can never be reached.",
        "До этого блока невозможно дойти.",
        "Ба ин блок расидан ғайриимкон аст.",
    ),
    "flow.button_not_connected": (
        "{count} button(s) are not connected to anything.",
        "Кнопок без связи: {count}.",
        "Тугмаҳои бе пайванд: {count}.",
    ),
    "flow.condition_branch_missing": (
        "Connect both “true” and “false” branches.",
        "Соедините обе ветки: «да» и «нет».",
        "Ҳар ду шохаро пайваст кунед: «ҳа» ва «не».",
    ),
    "flow.command_not_connected": (
        "Connect the command to a block.",
        "Соедините команду с блоком.",
        "Фармонро бо блок пайваст кунед.",
    ),
    "flow.unknown_variables": (
        "Variables used but never set: {names}.",
        "Переменные используются, но не заданы: {names}.",
        "Тағйирёбандаҳо истифода шудаанд, вале таъин нашудаанд: {names}.",
    ),
    "flow.text_too_long": (
        "Text is too long (max {limit} characters).",
        "Текст слишком длинный (максимум {limit} символов).",
        "Матн хеле дароз аст (ҳадди аксар {limit} аломат).",
    ),
    "flow.variable_required": (
        "Enter a variable name.",
        "Укажите имя переменной.",
        "Номи тағйирёбандаро ворид кунед.",
    ),
    "flow.variable_invalid": (
        "“{name}” is not a valid variable name (latin letters, digits, _).",
        "«{name}» — недопустимое имя переменной (латиница, цифры, _).",
        "«{name}» — номи нодурусти тағйирёбанда (ҳарфҳои лотинӣ, рақам, _).",
    ),
    "flow.command_invalid": (
        "A command must look like /help (latin letters, digits, _).",
        "Команда должна выглядеть как /help (латиница, цифры, _).",
        "Фармон бояд мисли /help бошад (ҳарфҳои лотинӣ, рақам, _).",
    ),
    "flow.message_empty": (
        "Add text, an image or a file.",
        "Добавьте текст, картинку или файл.",
        "Матн, расм ё файл илова кунед.",
    ),
    "flow.link_button_invalid": (
        "Every link button needs a label and an http(s) URL.",
        "У каждой кнопки-ссылки должны быть текст и ссылка http(s).",
        "Ҳар тугмаи пайванд бояд матн ва суроғаи http(s) дошта бошад.",
    ),
    "flow.text_required": (
        "Enter the text.",
        "Введите текст.",
        "Матнро ворид кунед.",
    ),
    "flow.buttons_required": (
        "Add at least one button.",
        "Добавьте хотя бы одну кнопку.",
        "Ақаллан як тугма илова кунед.",
    ),
    "flow.too_many_buttons": (
        "Too many buttons (max {limit}).",
        "Слишком много кнопок (максимум {limit}).",
        "Тугмаҳо хеле зиёданд (ҳадди аксар {limit}).",
    ),
    "flow.duplicate_button_ids": (
        "Buttons must have unique ids.",
        "У кнопок должны быть уникальные идентификаторы.",
        "Тугмаҳо бояд идентификаторҳои нотакрор дошта бошанд.",
    ),
    "flow.button_label_invalid": (
        "Each button needs a label up to {limit} characters.",
        "У каждой кнопки должен быть текст до {limit} символов.",
        "Ҳар тугма бояд матни то {limit} аломат дошта бошад.",
    ),
    "flow.input_type_invalid": (
        "Unknown answer type.",
        "Неизвестный тип ответа.",
        "Навъи номаълуми посух.",
    ),
    "flow.choices_required": (
        "Add answer options.",
        "Добавьте варианты ответа.",
        "Вариантҳои посухро илова кунед.",
    ),
    "flow.operator_invalid": (
        "Unknown condition operator.",
        "Неизвестный оператор условия.",
        "Оператори номаълуми шарт.",
    ),
    "flow.regex_invalid": (
        "The regular expression is invalid.",
        "Регулярное выражение некорректно.",
        "Ифодаи муқаррарӣ (regex) нодуруст аст.",
    ),
    "flow.prompt_required": (
        "Write an instruction for the AI.",
        "Напишите инструкцию для AI.",
        "Барои AI дастур нависед.",
    ),
    "flow.url_invalid": (
        "Enter a URL starting with http:// or https://.",
        "Укажите URL, начинающийся с http:// или https://.",
        "URL-ро ворид кунед, ки бо http:// ё https:// оғоз мешавад.",
    ),
    "flow.method_invalid": (
        "Unknown HTTP method.",
        "Неизвестный HTTP-метод.",
        "Усули номаълуми HTTP.",
    ),
    "flow.delay_invalid": (
        "Delay must be between 1 second and 24 hours.",
        "Пауза должна быть от 1 секунды до 24 часов.",
        "Таваққуф бояд аз 1 сония то 24 соат бошад.",
    ),
    # ------------------------------------------------------------------ runtime (shown to bot users)
    "runtime.no_flow": (
        "This bot is not set up yet.",
        "Этот бот ещё не настроен.",
        "Ин бот ҳанӯз танзим нашудааст.",
    ),
    "runtime.choose_option": (
        "Please choose one of the options below 👇",
        "Пожалуйста, выберите один из вариантов ниже 👇",
        "Лутфан яке аз вариантҳои зерро интихоб намоед 👇",
    ),
    "runtime.not_understood": (
        "Sorry, I didn't understand. Send /start to begin again.",
        "Извините, я не понял. Отправьте /start, чтобы начать заново.",
        "Бубахшед, нафаҳмидам. Барои аз нав оғоз кардан /start фиристед.",
    ),
    "runtime.invalid_text": (
        "Please send a text answer.",
        "Пожалуйста, отправьте ответ текстом.",
        "Лутфан посухро бо матн фиристед.",
    ),
    "runtime.invalid_number": (
        "Please enter a number.",
        "Пожалуйста, введите число.",
        "Лутфан рақам ворид намоед.",
    ),
    "runtime.invalid_email": (
        "That doesn't look like an e-mail. Example: name@mail.com",
        "Это не похоже на e-mail. Пример: name@mail.com",
        "Ин ба e-mail монанд нест. Мисол: name@mail.com",
    ),
    "runtime.invalid_phone": (
        "Please enter a valid phone number, e.g. +992 900 123456",
        "Введите корректный номер телефона, например +992 900 123456",
        "Лутфан рақами дурусти телефонро ворид кунед, масалан +992 900 123456",
    ),
    "runtime.invalid_choice": (
        "Please choose one of the options.",
        "Пожалуйста, выберите один из вариантов.",
        "Лутфан яке аз вариантҳоро интихоб кунед.",
    ),
    "runtime.chat_ended": (
        "Conversation finished. Send /start to begin again.",
        "Диалог завершён. Отправьте /start, чтобы начать заново.",
        "Гуфтугӯ анҷом ёфт. Барои аз нав оғоз кардан /start фиристед.",
    ),
    "runtime.text_only": (
        "Please send your question as text.",
        "Пожалуйста, напишите вопрос текстом.",
        "Лутфан саволатонро бо матн нависед.",
    ),
    "runtime.handoff": (
        "I'm connecting you with a manager. Please wait — we'll reply here.",
        "Соединяю вас с менеджером. Пожалуйста, подождите — мы ответим здесь.",
        "Шуморо бо менеҷер пайваст мекунам. Лутфан интизор шавед — дар ҳамин ҷо ҷавоб медиҳем.",
    ),
    "runtime.ai_limit": (
        "Sorry, I can't answer right now. Please contact us directly.",
        "Извините, сейчас я не могу ответить. Свяжитесь с нами напрямую.",
        "Бубахшед, ҳоло ҷавоб дода наметавонам. Бо мо мустақиман тамос гиред.",
    ),
    "runtime.ai_unavailable": (
        "Sorry, I'm a bit overloaded. Please repeat your question in a minute.",
        "Извините, я немного перегружен. Повторите вопрос через минуту.",
        "Бубахшед, каме сербор ҳастам. Пас аз як дақиқа саволатонро такрор кунед.",
    ),
    "runtime.empty_message": (
        "Write a message.",
        "Напишите сообщение.",
        "Паём нависед.",
    ),
    # ------------------------------------------------------------------ media, keyboards, payments (runtime)
    "runtime.share_phone": (
        "📱 Share my phone number",
        "📱 Отправить мой номер",
        "📱 Фиристодани рақами телефон",
    ),
    "runtime.share_location": (
        "📍 Send my location",
        "📍 Отправить геолокацию",
        "📍 Фиристодани макон (геолокатсия)",
    ),
    "runtime.invalid_photo": (
        "Please send a photo 📷",
        "Пожалуйста, отправьте фото 📷",
        "Лутфан акс фиристед 📷",
    ),
    "runtime.invalid_file": (
        "Please attach a file 📎",
        "Пожалуйста, прикрепите файл 📎",
        "Лутфан файл замима кунед 📎",
    ),
    "runtime.invalid_voice": (
        "Please send a voice message 🎙",
        "Пожалуйста, отправьте голосовое сообщение 🎙",
        "Лутфан паёми овозӣ фиристед 🎙",
    ),
    "runtime.invalid_location": (
        "Please share your location 📍 (tap the button below)",
        "Пожалуйста, отправьте геолокацию 📍 (нажмите кнопку ниже)",
        "Лутфан маконатонро фиристед 📍 (тугмаи зерро пахш кунед)",
    ),
    "runtime.invalid_media": (
        "Please send a photo, file or voice message 📎",
        "Пожалуйста, отправьте фото, файл или голосовое сообщение 📎",
        "Лутфан акс, файл ё паёми овозӣ фиристед 📎",
    ),
    "runtime.media_not_expected": (
        "I can't process files here. Please write your question as text 🙂",
        "Здесь я не могу обработать файл. Напишите, пожалуйста, вопрос текстом 🙂",
        "Дар ин ҷо файлро коркард карда наметавонам. Лутфан саволатонро бо матн нависед 🙂",
    ),
    "runtime.payment_reminder": (
        "Please complete the payment using the invoice above, or cancel.",
        "Оплатите счёт выше или отмените оплату.",
        "Пардохтро тавассути ҳисоби боло анҷом диҳед ё бекор кунед.",
    ),
    "runtime.payment_canceled": (
        "Payment canceled.",
        "Оплата отменена.",
        "Пардохт бекор карда шуд.",
    ),
    "runtime.payment_received": (
        "Payment received, thank you! ✅",
        "Оплата получена, спасибо! ✅",
        "Пардохт қабул шуд, ташаккур! ✅",
    ),
    "runtime.payment_unavailable": (
        "Online payment isn't available in this chat yet. Please contact us to pay.",
        "Онлайн-оплата в этом чате пока недоступна. Свяжитесь с нами для оплаты.",
        "Пардохти онлайн дар ин чат ҳанӯз дастрас нест. Барои пардохт бо мо тамос гиред.",
    ),
    "runtime.payment_link": (
        "Tap the button below to pay 👇",
        "Нажмите кнопку ниже, чтобы оплатить 👇",
        "Барои пардохт тугмаи зерро пахш кунед 👇",
    ),
    "runtime.test_pay": (
        "✅ Pay (test)",
        "✅ Оплатить (тест)",
        "✅ Пардохт (тест)",
    ),
    "runtime.cancel": (
        "❌ Cancel",
        "❌ Отмена",
        "❌ Бекор кардан",
    ),
    "runtime.upload_too_large": (
        "The file is larger than {mb} MB.",
        "Файл больше {mb} МБ.",
        "Файл аз {mb} МБ калон аст.",
    ),
    "runtime.upload_type": (
        "This file type is not supported.",
        "Этот тип файла не поддерживается.",
        "Ин навъи файл дастгирӣ намешавад.",
    ),
    # ------------------------------------------------------------------ new validator texts
    "flow.currency_invalid": (
        "Unsupported currency.",
        "Неподдерживаемая валюта.",
        "Асъори дастгиринашаванда.",
    ),
    "flow.amount_invalid": (
        "Enter a positive price (Stars must be a whole number).",
        "Укажите положительную цену (для Stars — целое число).",
        "Нархи мусбатро ворид кунед (барои Stars — адади бутун).",
    ),
    "flow.tags_required": (
        "Add at least one tag.",
        "Добавьте хотя бы один тег.",
        "Ақаллан як тег илова кунед.",
    ),
    "flow.sequence_required": (
        "Choose an auto-funnel.",
        "Выберите автоворонку.",
        "Автоворонкаро интихоб кунед.",
    ),
    "flow.keyboard_invalid": (
        "Keyboard must be inline or reply.",
        "Клавиатура должна быть inline или reply.",
        "Клавиатура бояд inline ё reply бошад.",
    ),
    # ------------------------------------------------------------------ orders, sequences, broadcasts
    "orders.refund_unsupported": (
        "Only Telegram Stars payments can be refunded from BotDelus. Refund card payments in your payment provider's dashboard.",
        "Из BotDelus можно вернуть только оплату Telegram Stars. Оплату картой возвращайте в кабинете платёжного провайдера.",
        "Аз BotDelus танҳо пардохтҳои Telegram Stars-ро баргардонидан мумкин аст. Пардохти кортро аз кабинети провайдер баргардонед.",
    ),
    "orders.not_paid": (
        "This order is not paid.",
        "Этот заказ не оплачен.",
        "Ин фармоиш пардохт нашудааст.",
    ),
    "orders.refund_failed": (
        "Telegram refused the refund: {detail}",
        "Telegram отклонил возврат: {detail}",
        "Telegram баргардонидани маблағро рад кард: {detail}",
    ),
    "sequences.not_found": (
        "Auto-funnel not found.",
        "Автоворонка не найдена.",
        "Автоворонка ёфт нашуд.",
    ),
    "broadcasts.schedule_past": (
        "The scheduled time must be in the future.",
        "Время отправки должно быть в будущем.",
        "Вақти фиристодан бояд дар оянда бошад.",
    ),
    "broadcasts.no_channels": (
        "Choose at least one connected channel.",
        "Выберите хотя бы один подключённый канал.",
        "Ақаллан як канали пайвастшударо интихоб кунед.",
    ),
    # ------------------------------------------------------------------ channels (WhatsApp / Instagram)
    "channels.verification_failed": (
        "Meta rejected the credentials: {detail}",
        "Meta отклонила данные доступа: {detail}",
        "Meta маълумоти дастрасиро рад кард: {detail}",
    ),
    "channels.already_connected": (
        "This account is already connected to another bot.",
        "Этот аккаунт уже подключён к другому боту.",
        "Ин ҳисоб аллакай ба боти дигар пайваст шудааст.",
    ),
    "channels.not_found": (
        "Channel not found.",
        "Канал не найден.",
        "Канал ёфт нашуд.",
    ),
    # ------------------------------------------------------------------ integrations
    "integrations.invalid_config": (
        "Integration settings are incomplete: {detail}",
        "Настройки интеграции неполные: {detail}",
        "Танзимоти интегратсия нопурра аст: {detail}",
    ),
    "integrations.google_failed": (
        "Google did not accept the authorization. Try connecting again.",
        "Google не принял авторизацию. Попробуйте подключиться снова.",
        "Google иҷозатро қабул накард. Дубора пайваст шавед.",
    ),
    "integrations.service_account_invalid": (
        "The service account JSON is invalid.",
        "JSON сервисного аккаунта некорректен.",
        "JSON-и ҳисоби хидматӣ нодуруст аст.",
    ),
    # ------------------------------------------------------------------ platform payments
    "payments.provider_unavailable": (
        "This payment method is not available.",
        "Этот способ оплаты недоступен.",
        "Ин усули пардохт дастрас нест.",
    ),
    "payments.free_plan": (
        "The free plan doesn't need payment.",
        "Бесплатный тариф не требует оплаты.",
        "Тарофаи ройгон пардохт талаб намекунад.",
    ),
    "payments.invalid_state": (
        "This invoice can't be changed now.",
        "Этот счёт сейчас нельзя изменить.",
        "Ин ҳисобро ҳоло иваз кардан мумкин нест.",
    ),
    "payments.receipt_invalid": (
        "Upload a JPG, PNG or PDF receipt up to {mb} MB.",
        "Загрузите чек в формате JPG, PNG или PDF до {mb} МБ.",
        "Чекро дар формати JPG, PNG ё PDF то {mb} МБ боргузорӣ кунед.",
    ),
    "payments.stripe_error": (
        "Card payment is temporarily unavailable.",
        "Оплата картой временно недоступна.",
        "Пардохт бо корт муваққатан дастрас нест.",
    ),
    "payments.receipt_uploaded": (
        "Receipt received. We'll activate the plan after checking it.",
        "Чек получен. Мы активируем тариф после проверки.",
        "Чек қабул шуд. Пас аз санҷиш тарофаро фаъол мекунем.",
    ),
}


def _localize(value, language: str):
    if isinstance(value, dict) and ({"en", "ru", "tg"} & set(value)):
        return value.get(language) or value.get("en") or value.get("ru") or ""
    return value


def t(key: str, language: str | None = None, **params) -> str:
    triple = MESSAGES.get(key)
    if triple is None:
        logger.warning("Missing message key: %s", key)
        return key
    lang = normalize_language(language)
    index = {"en": 0, "ru": 1, "tg": 2}.get(lang, 0)
    template = triple[index]
    if not params:
        return template
    try:
        return template.format(**{k: _localize(v, lang) for k, v in params.items()})
    except (KeyError, IndexError, ValueError):
        return template
