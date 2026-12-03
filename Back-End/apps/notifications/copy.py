"""Bilingual copy for every transactional e-mail."""

COMMON = {
    "en": {
        "greeting": "Hi {name},",
        "greeting_anon": "Hello,",
        "tagline": "AI bots without code",
        "rights": "All rights reserved.",
        "help": "Help center",
        "privacy": "Privacy",
        "sent_to": "This e-mail was sent to {email}.",
        "auto": "It is an automated message — please do not reply.",
        "team": "With care, the BotDelus team",
        "button_fallback": "If the button does not work, copy this link into your browser:",
    },
    "ru": {
        "greeting": "Здравствуйте, {name}!",
        "greeting_anon": "Здравствуйте!",
        "tagline": "AI-боты без программирования",
        "rights": "Все права защищены.",
        "help": "Центр помощи",
        "privacy": "Конфиденциальность",
        "sent_to": "Письмо отправлено на адрес {email}.",
        "auto": "Это автоматическое сообщение — отвечать на него не нужно.",
        "team": "С заботой, команда BotDelus",
        "button_fallback": "Если кнопка не работает, скопируйте ссылку в браузер:",
    },
    "tg": {
        "greeting": "Салом, {name}!",
        "greeting_anon": "Салом!",
        "tagline": "AI-ботҳо бидуни барномасозӣ",
        "rights": "Ҳамаи ҳуқуқҳо маҳфузанд.",
        "help": "Маркази кӯмак",
        "privacy": "Махфият",
        "sent_to": "Мактуб ба суроғаи {email} фиристода шуд.",
        "auto": "Ин паёми худкор аст — ба он ҷавоб додан лозим нест.",
        "team": "Бо эҳтиром, дастаи BotDelus",
        "button_fallback": "Агар тугма кор накунад, пайвандро ба браузер нусха гиред:",
    },
}

OTP_COMMON = {
    "en": {
        "code_label": "Your one-time code",
        "expires": "The code is valid for {minutes} minutes.",
        "copy_hint": "Code:",
        "security_title": "Keep it secret",
        "security": "Never share this code with anyone. BotDelus employees will never ask you for it.",
        "ignore": "Didn't request this? Simply ignore this e-mail — your account stays safe.",
        "details": "Request",
    },
    "ru": {
        "code_label": "Ваш одноразовый код",
        "expires": "Код действителен {minutes} минут.",
        "copy_hint": "Код:",
        "security_title": "Никому не сообщайте код",
        "security": "Не передавайте этот код никому. Сотрудники BotDelus никогда не попросят его у вас.",
        "ignore": "Не запрашивали код? Просто проигнорируйте это письмо — ваш аккаунт в безопасности.",
        "details": "Запрос",
    },
    "tg": {
        "code_label": "Рамзи якдафъаинаи шумо",
        "expires": "Рамз {minutes} дақиқа эътибор дорад.",
        "copy_hint": "Рамз:",
        "security_title": "Ин рамзро ба касе надиҳед",
        "security": "Ин рамзро ба касе нафиристед. Кормандони BotDelus ҳеҷ гоҳ онро намепурсанд.",
        "ignore": "Рамзро дархост накардаед? Ин мактубро нодида гиред — ҳисоби шумо бехатар аст.",
        "details": "Дархост",
    },
}

OTP = {
    "verify_email": {
        "en": {
            "subject": "{code} is your BotDelus verification code",
            "preheader": "Confirm your e-mail to activate your BotDelus account.",
            "badge": "E-mail verification",
            "title": "Confirm your e-mail",
            "intro": "Welcome to BotDelus! Enter the code below to confirm your e-mail address and activate your account.",
        },
        "ru": {
            "subject": "{code} — ваш код подтверждения BotDelus",
            "preheader": "Подтвердите почту, чтобы активировать аккаунт BotDelus.",
            "badge": "Подтверждение почты",
            "title": "Подтвердите вашу почту",
            "intro": "Добро пожаловать в BotDelus! Введите код ниже, чтобы подтвердить адрес электронной почты и активировать аккаунт.",
        },
        "tg": {
            "subject": "{code} — рамзи тасдиқи шумо дар BotDelus",
            "preheader": "Барои фаъолсозии ҳисоби BotDelus почтаро тасдиқ кунед.",
            "badge": "Тасдиқи почта",
            "title": "Почтаи худро тасдиқ намоед",
            "intro": "Ба BotDelus хуш омадед! Барои тасдиқи почтаи электронӣ ва фаъолсозии ҳисоб рамзи зерро ворид кунед.",
        },
    },
    "reset_password": {
        "en": {
            "subject": "{code} is your BotDelus password reset code",
            "preheader": "Use this code to set a new BotDelus password.",
            "badge": "Password reset",
            "title": "Reset your password",
            "intro": "We received a request to reset the password of your BotDelus account. Enter this code to create a new password.",
        },
        "ru": {
            "subject": "{code} — код для сброса пароля BotDelus",
            "preheader": "Используйте этот код, чтобы задать новый пароль BotDelus.",
            "badge": "Сброс пароля",
            "title": "Восстановление пароля",
            "intro": "Мы получили запрос на сброс пароля вашего аккаунта BotDelus. Введите этот код, чтобы задать новый пароль.",
        },
        "tg": {
            "subject": "{code} — рамзи барқарорсозии пароли BotDelus",
            "preheader": "Ин рамзро барои гузоштани пароли нави BotDelus истифода баред.",
            "badge": "Барқарорсозии парол",
            "title": "Барқарорсозии парол",
            "intro": "Мо дархости барқарорсозии пароли ҳисоби BotDelus-ро гирифтем. Барои гузоштани пароли нав ин рамзро ворид кунед.",
        },
    },
    "change_email": {
        "en": {
            "subject": "{code} — confirm your new BotDelus e-mail",
            "preheader": "Confirm the new e-mail address for your BotDelus account.",
            "badge": "E-mail change",
            "title": "Confirm your new e-mail",
            "intro": "You asked to use this address for your BotDelus account. Enter the code to confirm the change.",
        },
        "ru": {
            "subject": "{code} — подтвердите новую почту BotDelus",
            "preheader": "Подтвердите новый адрес почты для аккаунта BotDelus.",
            "badge": "Смена почты",
            "title": "Подтвердите новую почту",
            "intro": "Вы указали этот адрес для аккаунта BotDelus. Введите код, чтобы подтвердить изменение.",
        },
        "tg": {
            "subject": "{code} — почтаи нави BotDelus-ро тасдиқ кунед",
            "preheader": "Суроғаи нави почтаро барои ҳисоби BotDelus тасдиқ намоед.",
            "badge": "Ивази почта",
            "title": "Почтаи навро тасдиқ кунед",
            "intro": "Шумо ин суроғаро барои ҳисоби BotDelus нишон додед. Барои тасдиқи тағйирот рамзро ворид кунед.",
        },
    },
}

WALLET_APPROVED = {
    "en": {"subject": "+{amount} {currency} on your BotDelus balance ✅", "preheader": "Top-up #{number} is confirmed.",
           "badge": "Balance topped up", "title": "+{amount} {currency} added",
           "intro": "Great news! We checked your receipt and credited the money to your BotDelus balance.",
           "rows": [("Top-up", "#{number}"), ("Amount", "{amount} {currency}"), ("Balance now", "{balance} {currency}")],
           "cta": "Open my wallet", "outro": "Use the balance to pay for your plan in one click."},
    "ru": {"subject": "+{amount} {currency} на балансе BotDelus ✅", "preheader": "Пополнение #{number} подтверждено.",
           "badge": "Баланс пополнен", "title": "+{amount} {currency} зачислено",
           "intro": "Отличные новости! Мы проверили ваш чек и зачислили деньги на баланс BotDelus.",
           "rows": [("Пополнение", "#{number}"), ("Сумма", "{amount} {currency}"), ("Баланс сейчас", "{balance} {currency}")],
           "cta": "Открыть кошелёк", "outro": "Оплачивайте тариф с баланса в один клик."},
    "tg": {"subject": "+{amount} {currency} дар тавозуни BotDelus ✅", "preheader": "Пуркунии #{number} тасдиқ шуд.",
           "badge": "Тавозун пур шуд", "title": "+{amount} {currency} гузаронида шуд",
           "intro": "Хабари хуш! Мо чеки шуморо санҷидем ва маблағро ба тавозуни BotDelus гузаронидем.",
           "rows": [("Пуркунӣ", "#{number}"), ("Маблағ", "{amount} {currency}"), ("Тавозуни ҳозира", "{balance} {currency}")],
           "cta": "Кушодани ҳамён", "outro": "Тарофаро аз тавозун бо як клик пардохт намоед."},
}

WALLET_REJECTED = {
    "en": {"subject": "Top-up #{number} was not confirmed", "preheader": "Please check the receipt and try again.",
           "badge": "Top-up declined", "title": "We couldn't confirm the payment",
           "intro": "Unfortunately the receipt for top-up #{number} ({amount} {currency}) did not pass the check.",
           "reason_label": "Reason", "rows": [("Top-up", "#{number}"), ("Amount", "{amount} {currency}")],
           "cta": "Try again", "outro": "If you believe this is a mistake, reply to this e-mail — we will sort it out."},
    "ru": {"subject": "Пополнение #{number} не подтверждено", "preheader": "Проверьте чек и попробуйте ещё раз.",
           "badge": "Пополнение отклонено", "title": "Мы не смогли подтвердить оплату",
           "intro": "К сожалению, чек для пополнения #{number} ({amount} {currency}) не прошёл проверку.",
           "reason_label": "Причина", "rows": [("Пополнение", "#{number}"), ("Сумма", "{amount} {currency}")],
           "cta": "Попробовать снова", "outro": "Если это ошибка — просто ответьте на это письмо, и мы разберёмся."},
    "tg": {"subject": "Пуркунии #{number} тасдиқ нашуд", "preheader": "Чекро санҷида дубора кӯшиш кунед.",
           "badge": "Пуркунӣ рад шуд", "title": "Пардохтро тасдиқ карда нашуд",
           "intro": "Мутаассифона, чек барои пуркунии #{number} ({amount} {currency}) аз санҷиш нагузашт.",
           "reason_label": "Сабаб", "rows": [("Пуркунӣ", "#{number}"), ("Маблағ", "{amount} {currency}")],
           "cta": "Аз нав кӯшиш кунед", "outro": "Агар ин иштибоҳ бошад, ба ин мактуб ҷавоб диҳед — мо ҳал мекунем."},
}

WELCOME = {
    "en": {
        "subject": "Welcome to BotDelus, {name}! 🚀",
        "preheader": "Your account is ready — build your first AI bot in minutes.",
        "badge": "Welcome aboard",
        "title": "Your BotDelus account is ready",
        "intro": "You can now create smart bots for Telegram and your website — no code, no stress. Here is how to start:",
        "steps": [
            ("Describe your bot", "Write in plain words what the bot should do — the AI builds it for you."),
            ("Teach it your business", "Add documents, website links or FAQ so it answers like your best employee."),
            ("Publish in one click", "Connect Telegram or embed the web chat on your site and start receiving leads."),
        ],
        "cta": "Open BotDelus",
        "outro": "Questions? Ask the AI assistant inside BotDelus or take a short course in BotDelus Academy.",
    },
    "ru": {
        "subject": "Добро пожаловать в BotDelus, {name}! 🚀",
        "preheader": "Аккаунт готов — создайте первого AI-бота за несколько минут.",
        "badge": "Добро пожаловать",
        "title": "Ваш аккаунт BotDelus готов",
        "intro": "Теперь вы можете создавать умных ботов для Telegram и сайта — без кода и без стресса. С чего начать:",
        "steps": [
            ("Опишите бота", "Напишите простыми словами, что должен делать бот, — AI соберёт его за вас."),
            ("Научите его вашему бизнесу", "Добавьте документы, ссылки на сайт или FAQ — бот будет отвечать как лучший сотрудник."),
            ("Опубликуйте в один клик", "Подключите Telegram или встройте веб-чат на сайт и получайте заявки."),
        ],
        "cta": "Открыть BotDelus",
        "outro": "Есть вопросы? Спросите AI-ассистента внутри BotDelus или пройдите короткий курс в BotDelus Academy.",
    },
    "tg": {
        "subject": "Ба BotDelus хуш омадед, {name}! 🚀",
        "preheader": "Ҳисоб омода аст — аввалин боти AI-и худро дар чанд дақиқа созед.",
        "badge": "Хуш омадед",
        "title": "Ҳисоби BotDelus-и шумо омода аст",
        "intro": "Акнун метавонед барои Telegram ва сайт ботҳои оқил созед — бе код. Аз куҷо оғоз кунем:",
        "steps": [
            ("Ботро тавсиф кунед", "Бо сухани одӣ нависед, ки бот чӣ кор кунад — AI онро месозад."),
            ("Тиҷорататонро омӯзонед", "Ҳуҷҷатҳо, пайвандҳо ё FAQ илова кунед — бот мисли беҳтарин корманд ҷавоб медиҳад."),
            ("Бо як клик нашр кунед", "Telegram-ро пайваст кунед ё веб-чатро ба сайт гузоред ва дархостҳо гиред."),
        ],
        "cta": "Кушодани BotDelus",
        "outro": "Савол доред? Аз ассистенти AI дар дохили BotDelus пурсед ё курси кӯтоҳи Академияро гузаред.",
    },
}

PASSWORD_CHANGED = {
    "en": {
        "subject": "Your BotDelus password was changed",
        "preheader": "Security notice for your BotDelus account.",
        "badge": "Security",
        "title": "Your password was changed",
        "intro": "The password for your BotDelus account {email} was just changed, and all other devices were signed out.",
        "warn": "If this wasn't you, reset your password right away and contact our support.",
        "cta": "Reset password",
        "details": "Changed",
    },
    "ru": {
        "subject": "Пароль BotDelus изменён",
        "preheader": "Уведомление о безопасности аккаунта BotDelus.",
        "badge": "Безопасность",
        "title": "Ваш пароль изменён",
        "intro": "Пароль аккаунта BotDelus {email} только что изменён, а все остальные устройства вышли из аккаунта.",
        "warn": "Если это были не вы, немедленно сбросьте пароль и свяжитесь с поддержкой.",
        "cta": "Сбросить пароль",
        "details": "Изменено",
    },
    "tg": {
        "subject": "Пароли BotDelus иваз шуд",
        "preheader": "Огоҳии амниятӣ барои ҳисоби BotDelus.",
        "badge": "Амният",
        "title": "Пароли шумо иваз карда шуд",
        "intro": "Пароли ҳисоби BotDelus {email} ҳозир иваз карда шуд ва ҳамаи дастгоҳҳои дигар хориҷ шуданд.",
        "warn": "Агар ин шумо набудед, фавран паролро барқарор кунед ва бо дастгирӣ тамос гиред.",
        "cta": "Барқарорсозии парол",
        "details": "Иваз шуд",
    },
}

INVITATION = {
    "en": {
        "subject": "{inviter} invited you to “{workspace}” on BotDelus",
        "preheader": "Join your team on BotDelus.",
        "badge": "Team invitation",
        "title": "You're invited to a team",
        "intro": "{inviter} invited you to join the “{workspace}” workspace on BotDelus with the role: {role}.",
        "cta": "Accept invitation",
        "expires": "The invitation is valid for {days} days.",
    },
    "ru": {
        "subject": "{inviter} приглашает вас в «{workspace}» на BotDelus",
        "preheader": "Присоединяйтесь к команде в BotDelus.",
        "badge": "Приглашение в команду",
        "title": "Вас пригласили в команду",
        "intro": "{inviter} приглашает вас в рабочее пространство «{workspace}» на BotDelus с ролью: {role}.",
        "cta": "Принять приглашение",
        "expires": "Приглашение действует {days} дней.",
    },
    "tg": {
        "subject": "{inviter} шуморо ба «{workspace}» дар BotDelus даъват мекунад",
        "preheader": "Ба даста дар BotDelus ҳамроҳ шавед.",
        "badge": "Даъват ба даста",
        "title": "Шуморо ба даста даъват карданд",
        "intro": "{inviter} шуморо ба фазои кории «{workspace}» дар BotDelus бо нақши {role} даъват мекунад.",
        "cta": "Қабули даъват",
        "expires": "Даъватнома {days} рӯз эътибор дорад.",
    },
}

LEAD = {
    "en": {
        "subject": "🎯 New lead from {bot}",
        "preheader": "Your bot just collected a new request.",
        "badge": "New lead",
        "title": "You have a new lead",
        "intro": "Your bot “{bot}” has just collected a new request:",
        "cta": "Open leads",
    },
    "ru": {
        "subject": "🎯 Новая заявка от бота {bot}",
        "preheader": "Ваш бот только что получил новую заявку.",
        "badge": "Новая заявка",
        "title": "У вас новая заявка",
        "intro": "Ваш бот «{bot}» только что собрал новую заявку:",
        "cta": "Открыть заявки",
    },
    "tg": {
        "subject": "🎯 Дархости нав аз боти {bot}",
        "preheader": "Боти шумо дархости нав гирифт.",
        "badge": "Дархости нав",
        "title": "Дархости нав доред",
        "intro": "Боти шумо «{bot}» дархости нав ҷамъ овард:",
        "cta": "Кушодани дархостҳо",
    },
}

ROLE_NAMES = {
    "owner": {"en": "Owner", "ru": "Владелец", "tg": "Соҳиб"},
    "admin": {"en": "Administrator", "ru": "Администратор", "tg": "Администратор"},
    "editor": {"en": "Editor", "ru": "Редактор", "tg": "Муҳаррир"},
    "viewer": {"en": "Viewer", "ru": "Наблюдатель", "tg": "Мушоҳидакор"},
}
