"""Catalogue of builder blocks (used by the validator, the runtime and the frontend palette)."""
from __future__ import annotations

from apps.common.i18n import L, localized

INPUT_TYPES = ["text", "number", "email", "phone", "choice", "photo", "file", "voice", "location", "media"]
CONDITION_OPERATORS = ["equals", "not_equals", "contains", "not_contains", "starts_with", "gt", "gte", "lt", "lte",
                       "is_set", "is_empty", "regex", "has_tag"]
CURRENCIES = ["XTR", "USD", "EUR", "RUB", "UZS", "KZT", "TJS", "UAH", "GBP", "TRY", "INR", "AED"]
HTTP_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"]


def field(name, type_, label, *, required=False, default=None, options=None, help_text=None, max_length=None):
    spec = {"name": name, "type": type_, "label": label, "required": required}
    if default is not None:
        spec["default"] = default
    if options is not None:
        spec["options"] = options
    if help_text is not None:
        spec["help"] = help_text
    if max_length is not None:
        spec["max_length"] = max_length
    return spec


NODE_TYPES: dict[str, dict] = {
    "start": {
        "category": "trigger", "icon": "play", "color": "#22c55e", "waits": False, "outputs": ["default"],
        "label": L("Start", "Старт", "Оғоз"),
        "description": L("Where every conversation begins (/start).", "С этого блока начинается каждый диалог (/start).", "Ҳар гуфтугӯ аз ин блок оғоз мешавад (/start)."),
        "fields": [],
    },
    "command": {
        "category": "trigger", "icon": "terminal", "color": "#16a34a", "waits": False, "outputs": ["default"],
        "label": L("Command", "Команда", "Фармон"),
        "description": L("Alternative entry point, e.g. /help or /menu.", "Дополнительная точка входа, например /help или /menu.", "Нуқтаи вуруди иловагӣ, масалан /help ё /menu."),
        "fields": [field("command", "text", L("Command", "Команда", "Фармон"), required=True, default="/help", max_length=33)],
    },
    "message": {
        "category": "message", "icon": "message-square", "color": "#3b82f6", "waits": False, "outputs": ["default"],
        "label": L("Message", "Сообщение", "Паём"),
        "description": L("Send text, an image, a file or link buttons.", "Отправить текст, картинку, файл или кнопки-ссылки.", "Фиристодани матн, расм, файл ё тугмаҳои пайванд."),
        "fields": [
            field("text", "textarea", L("Text", "Текст", "Матн"), max_length=4096,
                  help_text=L("Use {{first_name}} and other variables.", "Используйте {{first_name}} и другие переменные.", "Аз {{first_name}} ва дигар тағйирёбандаҳо истифода баред.")),
            field("image_url", "url", L("Image URL", "Ссылка на картинку", "Пайванди расм")),
            field("file_url", "url", L("File URL", "Ссылка на файл", "Пайванди файл")),
            field("link_buttons", "link_buttons", L("Link buttons", "Кнопки-ссылки", "Тугмаҳои пайванд"), default=[]),
        ],
    },
    "buttons": {
        "category": "message", "icon": "list", "color": "#6366f1", "waits": True, "outputs": "dynamic:buttons",
        "label": L("Buttons menu", "Меню с кнопками", "Меню бо тугмаҳо"),
        "description": L("Ask the user to choose an option; each button has its own branch.",
                         "Предложить выбор; у каждой кнопки своя ветка.",
                         "Интихоб пешниҳод кунед; ҳар тугма шохаи худро дорад."),
        "fields": [
            field("text", "textarea", L("Question text", "Текст вопроса", "Матни савол"), required=True, max_length=4096),
            field("buttons", "buttons", L("Buttons", "Кнопки", "Тугмаҳо"), required=True, default=[]),
            field("keyboard", "select", L("Keyboard type", "Тип клавиатуры", "Навъи клавиатура"), default="inline",
                  options=["inline", "reply"],
                  help_text=L("inline — buttons under the message; reply — big buttons instead of the keyboard "
                              "(Telegram).", "inline — кнопки под сообщением; reply — большие кнопки вместо "
                                             "клавиатуры (Telegram).",
                              "inline — тугмаҳо дар зери паём; reply — тугмаҳои калон ба ҷои клавиатура (Telegram).")),
            field("columns", "number", L("Buttons per row", "Кнопок в ряд", "Тугмаҳо дар як сатр"), default=1),
        ],
    },
    "question": {
        "category": "input", "icon": "help-circle", "color": "#8b5cf6", "waits": True, "outputs": ["default"],
        "label": L("Question", "Вопрос", "Савол"),
        "description": L("Ask a question and save the answer into a variable.", "Задать вопрос и сохранить ответ в переменную.", "Савол дода посухро дар тағйирёбанда захира кунед."),
        "fields": [
            field("text", "textarea", L("Question", "Вопрос", "Савол"), required=True, max_length=4096),
            field("variable", "variable", L("Save answer to", "Сохранить ответ в", "Захираи посух дар"), required=True, default="answer"),
            field("input_type", "select", L("Answer type", "Тип ответа", "Навъи посух"), default="text", options=INPUT_TYPES,
                  help_text=L("phone/location show a one-tap share button in Telegram; photo/file/voice accept media "
                              "(voice is also turned into text).",
                              "phone/location показывают кнопку «поделиться» в Telegram; photo/file/voice принимают "
                              "файлы (голос также превращается в текст).",
                              "phone/location тугмаи фиристоданро дар Telegram нишон медиҳанд; photo/file/voice медиа қабул мекунанд.")),
            field("choices", "string_list", L("Choices (for type 'choice')", "Варианты (для типа «выбор»)", "Вариантҳо (барои навъи «choice»)"), default=[]),
            field("error_text", "text", L("Message on invalid answer", "Сообщение при неверном ответе", "Паём ҳангоми посухи нодуруст"), max_length=500),
        ],
    },
    "condition": {
        "category": "logic", "icon": "git-branch", "color": "#f59e0b", "waits": False, "outputs": ["true", "false"],
        "label": L("Condition", "Условие", "Шарт"),
        "description": L("Branch the flow depending on a variable.", "Разветвить сценарий по значению переменной.", "Сенарияро вобаста ба тағйирёбанда тақсим кунед."),
        "fields": [
            field("variable", "variable", L("Variable", "Переменная", "Тағйирёбанда"), required=True),
            field("operator", "select", L("Operator", "Оператор", "Оператор"), default="equals", options=CONDITION_OPERATORS),
            field("value", "text", L("Value", "Значение", "Қимат")),
        ],
    },
    "set_variable": {
        "category": "logic", "icon": "variable", "color": "#eab308", "waits": False, "outputs": ["default"],
        "label": L("Set variable", "Задать переменную", "Таъини тағйирёбанда"),
        "description": L("Store a value (supports {{variables}}).", "Сохранить значение (поддерживает {{переменные}}).", "Қиматро захира кунед ({{тағйирёбанда}}-ро дастгирӣ мекунад)."),
        "fields": [
            field("variable", "variable", L("Variable", "Переменная", "Тағйирёбанда"), required=True),
            field("value", "text", L("Value", "Значение", "Қимат"), default=""),
        ],
    },
    "ai_reply": {
        "category": "ai", "icon": "sparkles", "color": "#ec4899", "waits": False, "outputs": ["default"],
        "label": L("AI reply", "AI-ответ", "Посухи AI"),
        "description": L("Generate one AI message from your instruction.", "Сгенерировать одно AI-сообщение по инструкции.", "Як паёми AI аз рӯи дастур созед."),
        "fields": [
            field("prompt", "textarea", L("Instruction for AI", "Инструкция для AI", "Дастур барои AI"), required=True, max_length=4000),
            field("use_knowledge", "boolean", L("Use knowledge base", "Использовать базу знаний", "Истифодаи пойгоҳи дониш"), default=True),
            field("save_to", "variable", L("Also save to variable", "Сохранить также в переменную", "Инчунин дар тағйирёбанда захира шавад")),
            field("send", "boolean", L("Send to user", "Отправить пользователю", "Ба корбар фиристода шавад"), default=True),
        ],
    },
    "ai_chat": {
        "category": "ai", "icon": "bot", "color": "#d946ef", "waits": True, "outputs": ["exit"],
        "label": L("AI chat", "AI-чат", "Чати AI"),
        "description": L("Free conversation with AI using your knowledge base until the user types an exit word.",
                         "Свободный диалог с AI по базе знаний, пока пользователь не напишет слово выхода.",
                         "Сӯҳбати озод бо AI аз рӯи пойгоҳи дониш то калимаи баромад."),
        "fields": [
            field("intro_text", "textarea", L("Intro message", "Вступительное сообщение", "Паёми муқаддимавӣ"), max_length=2000),
            field("instructions", "textarea", L("Extra instructions", "Дополнительные инструкции", "Дастурҳои иловагӣ"), max_length=4000),
            field("use_knowledge", "boolean", L("Use knowledge base", "Использовать базу знаний", "Истифодаи пойгоҳи дониш"), default=True),
            field("exit_keywords", "string_list", L("Exit words", "Слова для выхода", "Калимаҳои баромад"), default=["/menu", "menu", "меню"]),
        ],
    },
    "http_request": {
        "category": "integration", "icon": "globe", "color": "#0ea5e9", "waits": False, "outputs": ["success", "error"],
        "label": L("HTTP request", "HTTP-запрос", "Дархости HTTP"), "feature": "http_request",
        "description": L("Call an external API and save the response.", "Вызвать внешний API и сохранить ответ.", "API-и беруниро даъват кунед ва посухро захира намоед."),
        "fields": [
            field("method", "select", L("Method", "Метод", "Усул"), default="GET", options=HTTP_METHODS),
            field("url", "text", L("URL", "URL", "URL"), required=True),
            field("headers", "keyvalue", L("Headers", "Заголовки", "Сарлавҳаҳо"), default={}),
            field("body", "json", L("JSON body", "JSON-тело", "Ҷисми JSON"), default={}),
            field("save_to", "variable", L("Save response to", "Сохранить ответ в", "Захираи посух дар"), default="http_response"),
            field("timeout", "number", L("Timeout (s)", "Таймаут (с)", "Интизорӣ (с)"), default=10),
        ],
    },
    "lead": {
        "category": "crm", "icon": "user-plus", "color": "#10b981", "waits": False, "outputs": ["default"],
        "label": L("Save lead", "Сохранить заявку", "Захираи дархост"),
        "description": L("Save collected answers as a lead and notify the team.",
                         "Сохранить собранные ответы как заявку и уведомить команду.",
                         "Посухҳои ҷамъшударо ҳамчун дархост захира кунед ва дастаро огоҳ намоед."),
        "fields": [
            field("title", "text", L("Lead title", "Название заявки", "Номи дархост"), default=""),
            field("fields", "string_list", L("Variables to save (empty = all)", "Переменные (пусто = все)", "Тағйирёбандаҳо (холӣ = ҳама)"), default=[]),
            field("notify", "boolean", L("E-mail the team", "Уведомить команду по e-mail", "Огоҳсозии даста тавассути e-mail"), default=True),
        ],
    },
    "payment": {
        "category": "commerce", "icon": "credit-card", "color": "#f97316", "waits": True,
        "outputs": ["paid", "not_paid"], "feature": "payments",
        "label": L("Payment", "Оплата", "Пардохт"),
        "description": L("Accept a payment in Telegram: Stars ⭐ (no contract needed) or cards via a payment provider.",
                         "Приём оплаты в Telegram: Stars ⭐ (без договора) или карты через платёжного провайдера.",
                         "Қабули пардохт дар Telegram: Stars ⭐ ё кортҳо тавассути провайдери пардохт."),
        "fields": [
            field("title", "text", L("Product / service", "Товар / услуга", "Мол / хизматрасонӣ"), required=True, max_length=32),
            field("description", "textarea", L("Description", "Описание", "Тавсиф"), max_length=255),
            field("amount", "text", L("Price", "Цена", "Нарх"), required=True, default="100",
                  help_text=L("Number or {{variable}}. For Stars — whole number of stars.",
                              "Число или {{переменная}}. Для Stars — целое число звёзд.",
                              "Рақам ё {{тағйирёбанда}}. Барои Stars — адади бутун.")),
            field("currency", "select", L("Currency", "Валюта", "Асъор"), default="XTR", options=CURRENCIES,
                  help_text=L("XTR = Telegram Stars. Other currencies need a payment provider token in bot settings.",
                              "XTR = Telegram Stars. Для других валют нужен токен платёжного провайдера в настройках бота.",
                              "XTR = Telegram Stars. Барои асъорҳои дигар токени провайдер дар танзимоти бот лозим аст.")),
            field("photo_url", "url", L("Product photo URL", "Ссылка на фото товара", "Пайванди акси мол")),
            field("text", "textarea", L("Message before the invoice", "Сообщение перед счётом", "Паём пеш аз ҳисоб")),
            field("payment_link", "url", L("Payment link for website/WhatsApp", "Ссылка на оплату для сайта/WhatsApp", "Пайванди пардохт барои сайт/WhatsApp")),
        ],
    },
    "tag": {
        "category": "crm", "icon": "tag", "color": "#06b6d4", "waits": False, "outputs": ["default"],
        "label": L("Tag contact", "Тег контакта", "Теги муштарӣ"),
        "description": L("Add or remove tags — use them for segmented broadcasts and conditions.",
                         "Добавить или убрать теги — для сегментированных рассылок и условий.",
                         "Тегҳоро илова ё нест кунед — барои паҳнкунӣ ва шартҳо."),
        "fields": [
            field("action", "select", L("Action", "Действие", "Амал"), default="add", options=["add", "remove"]),
            field("tags", "string_list", L("Tags", "Теги", "Тегҳо"), required=True, default=[]),
        ],
    },
    "sequence": {
        "category": "crm", "icon": "calendar-clock", "color": "#0891b2", "waits": False, "outputs": ["default"],
        "feature": "sequences",
        "label": L("Auto-funnel", "Автоворонка", "Автоворонка"),
        "description": L("Subscribe the contact to a timed message chain (or unsubscribe).",
                         "Подписать контакт на цепочку сообщений по расписанию (или отписать).",
                         "Муштариро ба занҷири паёмҳои вақтбандӣ обуна кунед."),
        "fields": [
            field("action", "select", L("Action", "Действие", "Амал"), default="subscribe",
                  options=["subscribe", "unsubscribe"]),
            field("sequence_id", "sequence", L("Sequence", "Цепочка", "Занҷир"), required=True),
        ],
    },
    "handoff": {
        "category": "crm", "icon": "headphones", "color": "#14b8a6", "waits": False, "outputs": [],
        "label": L("Handoff to operator", "Передать оператору", "Фиристодан ба оператор"),
        "description": L("Pause the bot and invite a human to the chat (Inbox).",
                         "Поставить бота на паузу и позвать человека в чат (Входящие).",
                         "Ботро таваққуф кунед ва операторро ба чат даъват намоед."),
        "fields": [
            field("text", "textarea", L("Message to user", "Сообщение пользователю", "Паём ба корбар"), max_length=2000),
            field("notify", "boolean", L("Notify the team", "Уведомить команду", "Огоҳсозии даста"), default=True),
        ],
    },
    "delay": {
        "category": "logic", "icon": "clock", "color": "#64748b", "waits": False, "outputs": ["default"],
        "label": L("Delay", "Пауза", "Таваққуф"),
        "description": L("Wait before the next block.", "Подождать перед следующим блоком.", "Пеш аз блоки навбатӣ интизор шавед."),
        "fields": [field("seconds", "number", L("Seconds", "Секунды", "Сония"), required=True, default=3)],
    },
    "end": {
        "category": "trigger", "icon": "square", "color": "#ef4444", "waits": False, "outputs": [],
        "label": L("End", "Конец", "Анҷом"),
        "description": L("Finish the conversation.", "Завершить диалог.", "Гуфтугӯро анҷом диҳед."),
        "fields": [field("text", "textarea", L("Final message", "Финальное сообщение", "Паёми ниҳоӣ"), max_length=4096)],
    },
}

CATEGORIES = {
    "trigger": L("Triggers", "Триггеры", "Триггерҳо"),
    "message": L("Messages", "Сообщения", "Паёмҳо"),
    "input": L("User input", "Ввод пользователя", "Вуруди корбар"),
    "logic": L("Logic", "Логика", "Мантиқ"),
    "ai": L("Artificial intelligence", "Искусственный интеллект", "Зеҳни сунъӣ (AI)"),
    "integration": L("Integrations", "Интеграции", "Интегратсияҳо"),
    "crm": L("Leads & operators", "Заявки и операторы", "Дархостҳо ва операторҳо"),
    "commerce": L("Payments", "Платежи", "Пардохтҳо"),
}

BUILTIN_VARIABLES = ["first_name", "last_name", "username", "user_id", "full_name", "language", "channel",
                     "bot_name", "last_input", "today", "now", "phone", "email"]


def node_catalog(language: str) -> dict:
    nodes = []
    for code, spec in NODE_TYPES.items():
        nodes.append({
            "type": code,
            "category": spec["category"],
            "label": localized(spec["label"], language),
            "description": localized(spec["description"], language),
            "icon": spec["icon"],
            "color": spec["color"],
            "waits_for_input": spec["waits"],
            "outputs": spec["outputs"],
            "plan_feature": spec.get("feature"),
            "fields": [
                {**f, "label": localized(f["label"], language),
                 **({"help": localized(f["help"], language)} if "help" in f else {})}
                for f in spec["fields"]
            ],
        })
    return {
        "nodes": nodes,
        "categories": [{"code": k, "label": localized(v, language)} for k, v in CATEGORIES.items()],
        "variables": BUILTIN_VARIABLES,
        "input_types": INPUT_TYPES,
        "operators": CONDITION_OPERATORS,
    }
