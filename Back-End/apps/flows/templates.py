"""Ready-made trilingual bot templates (each builds a valid graph in EN, RU or TG)."""
from __future__ import annotations

from apps.common.i18n import L, localized

from .builder import FlowBuilder
from .spec_templates import SPEC_TEMPLATES, build_spec_template, spec_extras

BACK = L("Type /menu anytime to return to the menu.", "Напишите /menu, чтобы вернуться в меню.", "Барои бозгашт ба меню ҳар вақт /menu нависед.")
MENU_PROMPT = L("How can I help you? Choose an option 👇", "Чем могу помочь? Выберите вариант 👇", "Чӣ тавр кӯмак кунам? Вариантро интихоб кунед 👇")
EXIT_WORDS = ["/menu", "menu", "меню"]


def _menu(b: FlowBuilder, options: list[tuple[str, dict]], text=MENU_PROMPT) -> str:
    return b.add("buttons", node_id="menu", text=text,
                 buttons=[{"id": oid, "label": label} for oid, label in options])


def _ai_chat(b: FlowBuilder, intro) -> str:
    return b.add("ai_chat", intro_text=intro, use_knowledge=True, exit_keywords=EXIT_WORDS, instructions="")


def _lead_branch(b: FlowBuilder, menu: str, handle: str, fields: list[str], title, thanks) -> None:
    questions = b.lead_questions(fields)
    lead = b.add("lead", title=title, fields=fields, notify=True)
    done = b.add("message", text=thanks)
    b.link(menu, questions[0], handle)
    b.chain(questions[-1], lead, done, menu)


def _info(b: FlowBuilder, menu: str, handle: str, text, link_label=None, url=None) -> None:
    data = {"text": text}
    if url:
        data["link_buttons"] = [{"label": link_label, "url": url}]
    node = b.add("message", **data)
    b.link(menu, node, handle)
    b.link(node, menu)


def build_customer_support(lang):
    b = FlowBuilder(lang)
    start = b.add("start", node_id="start")
    welcome = b.add("message", text=L("Hi, {{first_name}}! 👋 I'm the support assistant. I answer instantly 24/7.",
                                      "Здравствуйте, {{first_name}}! 👋 Я ассистент поддержки и отвечаю мгновенно 24/7.",
                                      "Салом, {{first_name}}! 👋 Ман ассистенти дастгирӣ ҳастам ва 24/7 фавран посух медиҳам."))
    menu = _menu(b, [("faq", L("❓ Ask a question", "❓ Задать вопрос", "❓ Савол додан")),
                     ("order", L("📦 Order status", "📦 Статус заказа", "📦 Ҳолати фармоиш")),
                     ("request", L("📝 Leave a request", "📝 Оставить заявку", "📝 Дархост гузоштан")),
                     ("human", L("👩‍💼 Talk to a human", "👩‍💼 Связаться с оператором", "👩‍💼 Тамос бо оператор"))])
    b.chain(start, welcome, menu)
    ai = _ai_chat(b, L("Ask me anything about our products and services 🙂 " + BACK["en"],
                       "Спросите меня о наших товарах и услугах 🙂 " + BACK["ru"],
                       "Дар бораи молҳо ва хизматҳои мо чизе хоҳед пурсед 🙂 " + BACK["tg"]))
    b.link(menu, ai, "faq")
    b.link(ai, menu, "exit")
    order_q = b.add("question", text=L("Please enter your order number 🔢", "Введите, пожалуйста, номер заказа 🔢", "Лутфан рақами фармоишро ворид кунед 🔢"),
                    variable="order_number", input_type="text")
    order_lead = b.add("lead", title=L("Order status request", "Запрос статуса заказа", "Дархости ҳолати фармоиш"), fields=["order_number"],
                       notify=True)
    order_done = b.add("message", text=L("Thank you! We'll check order {{order_number}} and reply here shortly ✅",
                                         "Спасибо! Мы проверим заказ {{order_number}} и скоро ответим здесь ✅",
                                         "Ташаккур! Фармоиши {{order_number}}-ро месанҷем ва ба зудӣ посух медиҳем ✅"))
    b.link(menu, order_q, "order")
    b.chain(order_q, order_lead, order_done, menu)
    _lead_branch(b, menu, "request", ["name", "phone", "comment"], L("Support request", "Заявка в поддержку", "Дархост ба дастгирӣ"),
                 L("Got it, {{name}}! Our team will contact you soon 🙌", "Принято, {{name}}! Мы скоро свяжемся с вами 🙌", "Қабул шуд, {{name}}! Мо ба зудӣ бо шумо тамос мегирем 🙌"))
    human = b.add("handoff", text=L("Connecting you with an operator 👩‍💼 Describe your question — we'll reply here.",
                                    "Подключаю оператора 👩‍💼 Опишите ваш вопрос — мы ответим здесь.",
                                    "Бо оператор пайваст мекунам 👩‍💼 Саволатонро нависед — ҳамин ҷо посух медиҳем."), notify=True)
    b.link(menu, human, "human")
    return b.build()


def build_lead_generation(lang):
    b = FlowBuilder(lang)
    start = b.add("start", node_id="start")
    welcome = b.add("message", text=L("Hello! 👋 Answer 3 quick questions and get a personal offer 🎁",
                                      "Здравствуйте! 👋 Ответьте на 3 коротких вопроса и получите персональное предложение 🎁",
                                      "Салом! 👋 Ба 3 саволи кӯтоҳ посух диҳед ва пешниҳоди шахсӣ гиред 🎁"))
    name = b.add("question", text=L("What's your name?", "Как вас зовут?", "Номи шумо чист?"), variable="name", input_type="text")
    interest = b.add("question", text=L("What are you interested in, {{name}}?", "Что вас интересует, {{name}}?", "Шумо ба чӣ шавқ доред, {{name}}?"),
                     variable="interest", input_type="choice",
                     choices=[L("Consultation", "Консультация", "Машварат"), L("Prices", "Цены", "Нархҳо"), L("Partnership", "Сотрудничество", "Ҳамкорӣ")])
    phone = b.add("question", text=LEAD_PHONE, variable="phone", input_type="phone")
    lead = b.add("lead", title=L("New lead", "Новая заявка", "Дархости нав"), fields=["name", "interest", "phone"], notify=True)
    end = b.add("end", text=L("Thank you, {{name}}! 🎉 A manager will call you within 15 minutes.",
                              "Спасибо, {{name}}! 🎉 Менеджер перезвонит вам в течение 15 минут.",
                              "Ташаккур, {{name}}! 🎉 Менеҷер дар давоми 15 дақиқа занг мезанад."))
    b.chain(start, welcome, name, interest, phone, lead, end)
    return b.build()


LEAD_PHONE = L("Leave your phone number and we'll contact you 📞", "Оставьте номер телефона, и мы свяжемся с вами 📞", "Рақами телефонатонро гузоред, мо бо шумо тамос мегирем 📞")


def build_restaurant(lang):
    b = FlowBuilder(lang)
    start = b.add("start", node_id="start")
    welcome = b.add("message", text=L("Welcome, {{first_name}}! 🍽 Delicious food is just a tap away.",
                                      "Добро пожаловать, {{first_name}}! 🍽 Вкусная еда в одно касание.",
                                      "Хуш омадед, {{first_name}}! 🍽 Таомҳои лазиз танҳо бо як клик."))
    menu = _menu(b, [("food", L("📖 Menu", "📖 Меню", "📖 Меню")), ("book", L("🪑 Book a table", "🪑 Забронировать стол", "🪑 Брони миз")),
                     ("delivery", L("🚚 Delivery", "🚚 Доставка", "🚚 Расонидан")), ("contacts", L("📍 Address & hours", "📍 Адрес и часы", "📍 Суроға ва соат")),
                     ("ask", L("💬 Ask a question", "💬 Задать вопрос", "💬 Савол додан"))])
    b.chain(start, welcome, menu)
    _info(b, menu, "food", L("Our menu is waiting for you 😋", "Наше меню ждёт вас 😋", "Менюи мо шуморо интизор аст 😋"),
          L("Open menu", "Открыть меню", "Кушодани меню"), "https://example.com/menu")
    _lead_branch(b, menu, "book", ["date", "guests", "name", "phone"], L("Table booking", "Бронь стола", "Брони миз"),
                 L("Your table is requested for {{date}} ✅ We'll confirm by phone.",
                   "Бронь на {{date}} принята ✅ Мы подтвердим её по телефону.",
                   "Брон барои {{date}} қабул шуд ✅ Бо телефон тасдиқ мекунем."))
    _info(b, menu, "delivery", L("🚚 Free delivery from [amount]. Average time — 45 minutes.",
                                 "🚚 Бесплатная доставка от [сумма]. Среднее время — 45 минут.",
                                 "🚚 Расонидани ройгон аз [маблағ]. Вақти миёна — 45 дақиқа."))
    _info(b, menu, "contacts", L("📍 [address]\n🕙 Every day 10:00–23:00\n📞 [phone]",
                                 "📍 [адрес]\n🕙 Ежедневно 10:00–23:00\n📞 [телефон]",
                                 "📍 [суроға]\n🕙 Ҳар рӯз 10:00–23:00\n📞 [телефон]"))
    ai = _ai_chat(b, L("Ask about dishes, allergens or events 🙂 " + BACK["en"],
                       "Спросите о блюдах, аллергенах или мероприятиях 🙂 " + BACK["ru"],
                       "Дар бораи таомҳо ё чорабиниҳо пурсед 🙂 " + BACK["tg"]))
    b.link(menu, ai, "ask")
    b.link(ai, menu, "exit")
    return b.build()


def build_online_store(lang):
    b = FlowBuilder(lang)
    start = b.add("start", node_id="start")
    welcome = b.add("message", text=L("Hi, {{first_name}}! 🛍 Welcome to our store.",
                                      "Привет, {{first_name}}! 🛍 Добро пожаловать в наш магазин.",
                                      "Салом, {{first_name}}! 🛍 Ба мағозаи мо хуш омадед."))
    menu = _menu(b, [("catalog", L("🛍 Catalog", "🛍 Каталог", "🛍 Феҳрист")), ("sale", L("🔥 Promotions", "🔥 Акции", "🔥 Аксияҳо")),
                     ("order", L("🛒 Place an order", "🛒 Оформить заказ", "🛒 Фармоиш додан")),
                     ("consultant", L("🤖 AI consultant", "🤖 AI-консультант", "🤖 Мушовири AI")),
                     ("shipping", L("🚚 Delivery & payment", "🚚 Доставка и оплата", "🚚 Расонидан ва пардохт"))])
    b.chain(start, welcome, menu)
    _info(b, menu, "catalog", L("Browse the full catalog 👇", "Смотрите весь каталог 👇", "Тамоми феҳристро бинед 👇"),
          L("Open catalog", "Открыть каталог", "Кушодани феҳрист"), "https://example.com/catalog")
    _info(b, menu, "sale", L("🔥 This week: −20% on bestsellers! Use code BOT20.",
                             "🔥 На этой неделе: −20% на хиты продаж! Промокод BOT20.",
                             "🔥 Ин ҳафта: −20% ба молҳои беҳтарин! Промокод BOT20."))
    _lead_branch(b, menu, "order", ["comment", "name", "phone", "city"], L("New order", "Новый заказ", "Фармоиши нав"),
                 L("Thank you for the order, {{name}}! 🎉 A manager will confirm it soon.",
                   "Спасибо за заказ, {{name}}! 🎉 Менеджер скоро его подтвердит.",
                   "Барои фармоиш ташаккур, {{name}}! 🎉 Менеҷер ба зудӣ тасдиқ мекунад."))
    ai = _ai_chat(b, L("I'll help you choose the perfect product 🙂 What are you looking for? " + BACK["en"],
                       "Помогу выбрать идеальный товар 🙂 Что вы ищете? " + BACK["ru"],
                       "Дар интихоби моли мувофиқ кӯмак мекунам 🙂 Чӣ меҷӯед? " + BACK["tg"]))
    b.link(menu, ai, "consultant")
    b.link(ai, menu, "exit")
    _info(b, menu, "shipping", L("🚚 Delivery 1–3 days. 💳 Card, cash or transfer.",
                                 "🚚 Доставка 1–3 дня. 💳 Карта, наличные или перевод.",
                                 "🚚 Расонидан 1–3 рӯз. 💳 Корт, нақд ё интиқол."))
    return b.build()


def build_ai_assistant(lang):
    b = FlowBuilder(lang)
    start = b.add("start", node_id="start")
    welcome = b.add("message", text=L("Hi, {{first_name}}! 🤖 I'm an AI assistant. Ask me anything about our company.",
                                      "Привет, {{first_name}}! 🤖 Я AI-ассистент. Спрашивайте что угодно о нашей компании.",
                                      "Салом, {{first_name}}! 🤖 Ман AI-ассистент ҳастам. Дар бораи ширкати мо ҳар чӣ хоҳед пурсед."))
    ai = b.add("ai_chat", intro_text="", use_knowledge=True, instructions="",
               exit_keywords=["/operator", "operator", "оператор"])
    human = b.add("handoff", text=L("I'm calling a human colleague 👩‍💼 Please wait a moment.",
                                    "Зову коллегу-человека 👩‍💼 Подождите немного.",
                                    "Ҳамкори инсонро даъват мекунам 👩‍💼 Лутфан каме интизор шавед."), notify=True)
    b.chain(start, welcome, ai)
    b.link(ai, human, "exit")
    return b.build()


def build_appointment(lang):
    b = FlowBuilder(lang)
    start = b.add("start", node_id="start")
    welcome = b.add("message", text=L("Hello, {{first_name}}! 🗓 Book a visit in less than a minute.",
                                      "Здравствуйте, {{first_name}}! 🗓 Запишитесь на приём меньше чем за минуту.",
                                      "Салом, {{first_name}}! 🗓 Дар камтар аз як дақиқа ба қабул сабт шавед."))
    menu = _menu(b, [("book", L("📅 Book an appointment", "📅 Записаться", "📅 Сабт шудан")),
                     ("prices", L("💰 Prices", "💰 Цены", "💰 Нархҳо")),
                     ("contacts", L("📍 Contacts", "📍 Контакты", "📍 Тамос")),
                     ("ask", L("❓ Questions", "❓ Вопросы", "❓ Саволҳо"))])
    b.chain(start, welcome, menu)
    service = b.add("question", text=L("Which service do you need?", "Какая услуга вам нужна?", "Кадом хизмат ба шумо лозим аст?"), variable="service",
                    input_type="choice", choices=[L("Consultation", "Консультация", "Машварат"), L("Procedure", "Процедура", "Расмиёт"),
                                                  L("Other", "Другое", "Дигар")])
    rest = b.lead_questions(["date", "name", "phone"])
    lead = b.add("lead", title=L("Appointment", "Запись на приём", "Сабт ба қабул"), fields=["service", "date", "name", "phone"],
                 notify=True)
    done = b.add("message", text=L("You're booked for {{service}} on {{date}} ✅ We'll send a reminder.",
                                   "Вы записаны: {{service}}, {{date}} ✅ Мы пришлём напоминание.",
                                   "Шумо ба {{service}} дар {{date}} сабт шудед ✅ Ёдраскунӣ мефиристем."))
    b.link(menu, service, "book")
    b.chain(service, rest[0])
    b.chain(rest[-1], lead, done, menu)
    _info(b, menu, "prices", L("💰 Consultation — [price]\n💆 Procedure — from [price]",
                               "💰 Консультация — [цена]\n💆 Процедура — от [цена]",
                               "💰 Машварат — [нарх]\n💆 Хизмат — аз [нарх]"))
    _info(b, menu, "contacts", L("📍 [address]\n📞 [phone]\n🕙 Mon–Sat 9:00–19:00",
                                 "📍 [адрес]\n📞 [телефон]\n🕙 Пн–Сб 9:00–19:00",
                                 "📍 [суроға]\n📞 [телефон]\n🕙 Дш–Шн 9:00–19:00"))
    ai = _ai_chat(b, L("Ask about services, preparation or prices 🙂 " + BACK["en"],
                       "Спросите об услугах, подготовке или ценах 🙂 " + BACK["ru"],
                       "Дар бораи хизматҳо, омодагӣ ё нархҳо пурсед 🙂 " + BACK["tg"]))
    b.link(menu, ai, "ask")
    b.link(ai, menu, "exit")
    return b.build()


def build_feedback_survey(lang):
    b = FlowBuilder(lang)
    start = b.add("start", node_id="start")
    welcome = b.add("message", text=L("Hi, {{first_name}}! 🙏 Help us get better — it takes 30 seconds.",
                                      "Привет, {{first_name}}! 🙏 Помогите нам стать лучше — это займёт 30 секунд.",
                                      "Салом, {{first_name}}! 🙏 Барои беҳтар шуданамон кӯмак кунед — 30 сония вақт мегирад."))
    rating = b.add("question", text=L("How would you rate us from 1 to 5? ⭐", "Оцените нас от 1 до 5 ⭐", "Моро аз 1 то 5 баҳо диҳед ⭐"),
                   variable="rating", input_type="choice", choices=["5", "4", "3", "2", "1"])
    check = b.add("condition", variable="rating", operator="gte", value="4")
    happy = b.add("message", text=L("Wow, thank you! 😊 We'd love a public review:", "Ура, спасибо! 😊 Будем рады отзыву:", "Олиҷаноб, ташаккур! 😊 Аз фикратон хурсанд мешавем:"),
                  link_buttons=[{"label": L("Leave a review", "Оставить отзыв", "Гузоштани фикр"), "url": "https://example.com/review"}])
    happy_end = b.add("end", text=L("Have a great day! 🌟", "Хорошего дня! 🌟", "Рӯзи хуш! 🌟"))
    improve = b.add("question", text=L("What should we improve?", "Что нам улучшить?", "Чиро беҳтар кунем?"), variable="improve",
                    input_type="text")
    lead = b.add("lead", title=L("Negative feedback", "Негативный отзыв", "Фикри манфӣ"), fields=["rating", "improve"], notify=True)
    sad_end = b.add("end", text=L("Thank you for your honesty 🙏 We'll fix it.", "Спасибо за честность 🙏 Мы всё исправим.", "Барои самимиятатон ташаккур 🙏 Мо онро ислоҳ мекунем."))
    b.chain(start, welcome, rating, check)
    b.link(check, happy, "true")
    b.link(check, improve, "false")
    b.chain(happy, happy_end)
    b.chain(improve, lead, sad_end)
    return b.build()


def build_online_school(lang):
    b = FlowBuilder(lang)
    start = b.add("start", node_id="start")
    welcome = b.add("message", text=L("Hi, {{first_name}}! 🎓 Learn new skills with us.",
                                      "Привет, {{first_name}}! 🎓 Осваивайте новые навыки вместе с нами.",
                                      "Салом, {{first_name}}! 🎓 Малакаҳои навро бо мо омӯзед."))
    menu = _menu(b, [("courses", L("🎓 Courses", "🎓 Курсы", "🎓 Курсҳо")), ("schedule", L("🗓 Schedule", "🗓 Расписание", "🗓 Ҷадвал")),
                     ("enroll", L("✍️ Enroll", "✍️ Записаться", "✍️ Сабт шудан")), ("tutor", L("🤖 AI tutor", "🤖 AI-репетитор", "🤖 Омӯзгори AI"))])
    b.chain(start, welcome, menu)
    _info(b, menu, "courses", L("📚 Our courses: [course 1], [course 2], [course 3].",
                                "📚 Наши курсы: [курс 1], [курс 2], [курс 3].",
                                "📚 Курсҳои мо: [курс 1], [курс 2], [курс 3]."),
          L("All courses", "Все курсы", "Ҳамаи курсҳо"), "https://example.com/courses")
    _info(b, menu, "schedule", L("🗓 New groups start every Monday. Classes online, 3 times a week.",
                                 "🗓 Новые группы стартуют каждый понедельник. Занятия онлайн 3 раза в неделю.",
                                 "🗓 Гурӯҳҳои нав ҳар душанбе оғоз меёбанд. Дарсҳо онлайн 3 бор дар ҳафта."))
    _lead_branch(b, menu, "enroll", ["name", "phone", "comment"], L("Course enrollment", "Запись на курс", "Сабт ба курс"),
                 L("Great, {{name}}! 🎉 A curator will contact you to pick a group.",
                   "Отлично, {{name}}! 🎉 Куратор свяжется с вами и подберёт группу.",
                   "Олӣ, {{name}}! 🎉 Куратор бо шумо тамос гирифта гурӯҳро интихоб мекунад."))
    ai = _ai_chat(b, L("I'm your AI tutor 🤖 Ask me to explain any topic. " + BACK["en"],
                       "Я ваш AI-репетитор 🤖 Попросите объяснить любую тему. " + BACK["ru"],
                       "Ман омӯзгори AI-и шумо ҳастам 🤖 Дилхоҳ мавзӯъро пурсед. " + BACK["tg"]))
    b.link(menu, ai, "tutor")
    b.link(ai, menu, "exit")
    return b.build()


def build_paid_service(lang):
    b = FlowBuilder(lang)
    start = b.add("start", node_id="start")
    welcome = b.add("message", text=L("Hi, {{first_name}}! 👋 Book a paid consultation right here — payment takes "
                                      "10 seconds with Telegram Stars ⭐",
                                      "Здравствуйте, {{first_name}}! 👋 Запишитесь на "
                                      "платную консультацию прямо здесь — оплата за 10 секунд через Telegram Stars ⭐",
                                      "Салом, {{first_name}}! 👋 Ба машварати пулакӣ ҳамин ҷо сабт шавед — пардохт дар "
                                      "10 сония тавассути Telegram Stars ⭐"))
    menu = _menu(b, [("buy", L("💳 Book & pay", "💳 Записаться и оплатить", "💳 Сабт ва пардохт")),
                     ("about", L("ℹ️ What's included", "ℹ️ Что входит", "ℹ️ Чӣ дохил аст")),
                     ("ask", L("💬 Ask a question", "💬 Задать вопрос", "💬 Савол додан"))])
    b.chain(start, welcome, menu)
    name = b.add("question", text=L("How can we address you? ✍️", "Как к вам обращаться? ✍️", "Ба шумо чӣ гуна муроҷиат кунем? ✍️"), variable="name",
                 input_type="text")
    phone = b.add("question", text=L("Tap the button below to share your phone 📱",
                                     "Нажмите кнопку ниже, чтобы отправить номер 📱",
                                     "Тугмаи зерро пахш кунед, то рақаматонро фиристед 📱"), variable="phone", input_type="phone")
    pay = b.add("payment", title=L("Consultation 60 min", "Консультация 60 мин", "Машварати 60 дақиқа"),
                description=L("Personal online consultation with an expert", "Персональная онлайн-консультация эксперта", "Машварати инфиродии онлайн бо коршинос"),
                amount="250", currency="XTR")
    tag = b.add("tag", action="add", tags=["paid"])
    lead = b.add("lead", title=L("Paid consultation", "Оплаченная консультация", "Машварати пардохтшуда"), fields=["name", "phone"], notify=True)
    thanks = b.add("message", text=L("Payment received, {{name}}! ✅ We'll message you to agree on the time.",
                                     "Оплата получена, {{name}}! ✅ Мы напишем вам, чтобы согласовать время.",
                                     "Пардохт қабул шуд, {{name}}! ✅ Барои мувофиқаи вақт ба шумо менависем."))
    canceled = b.add("message", text=L("No problem — you can pay later from the menu.",
                                       "Ничего страшного — оплатить можно позже из меню.",
                                       "Боке нест — дертар аз меню пардохт кардан мумкин аст."))
    b.link(menu, name, "buy")
    b.chain(name, phone, pay)
    b.link(pay, tag, "paid")
    b.chain(tag, lead, thanks, menu)
    b.link(pay, canceled, "not_paid")
    b.link(canceled, menu)
    _info(b, menu, "about", L("✅ 60-minute video call\n✅ Action plan in PDF\n✅ 7 days of chat support",
                              "✅ Видеозвонок 60 минут\n✅ План действий в PDF\n✅ 7 дней поддержки в чате",
                              "✅ Занги видеоӣ 60 дақиқа\n✅ Нақшаи амал дар PDF\n✅ 7 рӯз дастгирӣ дар чат"))
    ai = _ai_chat(b, L("Ask anything about the consultation 🙂 " + BACK["en"],
                       "Спросите что угодно о консультации 🙂 " + BACK["ru"],
                       "Дар бораи машварат ҳар чӣ хоҳед пурсед 🙂 " + BACK["tg"]))
    b.link(menu, ai, "ask")
    b.link(ai, menu, "exit")
    return b.build()


TEMPLATES = [
    {
        "slug": "customer-support", "category": "support", "icon": "life-buoy", "popular": True,
        "name": L("Customer support 24/7", "Поддержка клиентов 24/7", "Дастгирии муштариён 24/7"),
        "description": L("AI answers questions from your knowledge base, checks orders and calls an operator.",
                         "AI отвечает по базе знаний, принимает запросы о заказах и зовёт оператора.",
                         "AI аз рӯи пойгоҳи дониш ҷавоб медиҳад, фармоишҳоро месанҷад ва операторро даъват мекунад."),
        "features": [L("AI answers from FAQ", "AI-ответы по FAQ", "Посухҳои AI аз FAQ"),
                     L("Order status", "Статус заказа", "Ҳолати фармоиш"),
                     L("Human handoff", "Передача оператору", "Супоридан ба оператор")],
        "keywords": {"support", "help", "service", "поддерж", "помощ", "сервис", "клиент"},
        "build": build_customer_support,
    },
    {
        "slug": "lead-generation", "category": "sales", "icon": "magnet", "popular": True,
        "name": L("Lead generation", "Сбор заявок", "Ҷамъоварии дархостҳо"),
        "description": L("Qualifies visitors with 3 questions and sends you hot leads.",
                         "Квалифицирует посетителей тремя вопросами и присылает горячие заявки.",
                         "Бо 3 савол меҳмононро арзёбӣ карда дархостҳои гарм мефиристад."),
        "features": [L("Quiz-style questions", "Вопросы-квиз", "Саволҳои квиз"),
                     L("Phone validation", "Проверка телефона", "Санҷиши телефон"),
                     L("Instant e-mail alerts", "Мгновенные уведомления", "Огоҳиномаҳои фаврӣ")],
        "keywords": {"lead", "sales", "client", "заявк", "продаж", "лид", "клиент", "маркет"},
        "build": build_lead_generation,
    },
    {
        "slug": "restaurant", "category": "food", "icon": "utensils", "popular": True,
        "name": L("Restaurant & café", "Ресторан и кафе", "Тарабхона ва қаҳвахона"),
        "description": L("Menu, table booking, delivery info and an AI waiter.",
                         "Меню, бронирование столов, доставка и AI-официант.",
                         "Меню, брони миз, расонидан ва пешхизмати AI."),
        "features": [L("Table booking", "Бронь столов", "Брони миз"),
                     L("Menu link", "Ссылка на меню", "Пайванди меню"),
                     L("AI waiter", "AI-официант", "Пешхизмати AI")],
        "keywords": {"restaurant", "cafe", "food", "coffee", "pizza", "ресторан", "кафе", "еда", "кофе", "пицц", "доставк"},
        "build": build_restaurant,
    },
    {
        "slug": "online-store", "category": "ecommerce", "icon": "shopping-bag", "popular": True,
        "name": L("Online store", "Интернет-магазин", "Мағозаи онлайн"),
        "description": L("Catalog, promotions, orders and an AI shopping consultant.",
                         "Каталог, акции, заказы и AI-консультант по товарам.",
                         "Феҳрист, аксияҳо, фармоишҳо ва мушовири AI."),
        "features": [L("Order form", "Форма заказа", "Шакли фармоиш"),
                     L("AI consultant", "AI-консультант", "Мушовири AI"),
                     L("Promotions", "Акции", "Аксияҳо")],
        "keywords": {"shop", "store", "ecommerce", "product", "магазин", "товар", "одежд", "заказ"},
        "build": build_online_store,
    },
    {
        "slug": "ai-assistant", "category": "ai", "icon": "sparkles", "popular": True,
        "name": L("AI assistant", "AI-ассистент", "AI-ассистент"),
        "description": L("A smart assistant trained on your documents, with handoff to a human.",
                         "Умный ассистент, обученный на ваших документах, с передачей человеку.",
                         "Ассистенти оқил, ки аз рӯи ҳуҷҷатҳои шумо омӯхта шудааст, бо интиқол ба инсон."),
        "features": [L("Knowledge base", "База знаний", "Пойгоҳи дониш"),
                     L("Free conversation", "Свободный диалог", "Сӯҳбати озод"),
                     L("Handoff", "Передача оператору", "Супоридан ба оператор")],
        "keywords": {"ai", "assistant", "gpt", "consult", "ассистент", "консульт", "умный", "ии"},
        "build": build_ai_assistant,
    },
    {
        "slug": "appointment-booking", "category": "services", "icon": "calendar", "popular": False,
        "name": L("Appointment booking", "Запись на приём", "Сабт ба қабул"),
        "description": L("For clinics, salons and consultants: services, prices and booking.",
                         "Для клиник, салонов и консультантов: услуги, цены и запись.",
                         "Барои клиникаҳо, салонҳо ва мушовирон: хизматҳо, нархҳо ва сабт."),
        "features": [L("Service choice", "Выбор услуги", "Интихоби хизмат"),
                     L("Booking form", "Форма записи", "Шакли сабт"),
                     L("AI answers", "AI-ответы", "Посухҳои AI")],
        "keywords": {"clinic", "doctor", "dental", "booking", "appointment", "клиник", "врач", "запис", "стомат", "медицин", "приём"},
        "build": build_appointment,
    },
    {
        "slug": "feedback-survey", "category": "marketing", "icon": "star", "popular": False,
        "name": L("Feedback survey", "Опрос и отзывы", "Пурсиш ва фикрҳо"),
        "description": L("Collects ratings, sends happy clients to reviews and alerts you about problems.",
                         "Собирает оценки, направляет довольных к отзывам и сообщает о проблемах.",
                         "Баҳоҳоро ҷамъ мекунад, муштариёни розиро ба тақриз мефиристад ва аз мушкилот огоҳ месозад."),
        "features": [L("Rating 1–5", "Оценка 1–5", "Баҳо 1–5"),
                     L("Smart branching", "Умные ветки", "Шохаҳои оқил"),
                     L("Review link", "Ссылка на отзыв", "Пайванди тақриз")],
        "keywords": {"feedback", "survey", "review", "nps", "отзыв", "опрос", "оценк"},
        "build": build_feedback_survey,
    },
    {
        "slug": "online-school", "category": "education", "icon": "graduation-cap", "popular": False,
        "name": L("Online school", "Онлайн-школа", "Мактаби онлайн"),
        "description": L("Courses, schedule, enrollment and an AI tutor for students.",
                         "Курсы, расписание, запись и AI-репетитор для учеников.",
                         "Курсҳо, ҷадвал, сабти ном ва омӯзгори AI барои донишҷӯён."),
        "features": [L("Enrollment form", "Форма записи", "Шакли сабт"),
                     L("AI tutor", "AI-репетитор", "Омӯзгори AI"),
                     L("Schedule", "Расписание", "Ҷадвал")],
        "keywords": {"school", "course", "education", "learn", "школ", "курс", "обучен", "образован", "репетитор"},
        "build": build_online_school,
    },
]
TEMPLATES.append({
    "slug": "paid-service", "category": "commerce", "icon": "credit-card", "popular": True,
    "name": L("Paid service (Telegram Stars)", "Платная услуга (Telegram Stars)", "Хизмати пулакӣ (Telegram Stars)"),
    "description": L("Collects contact details and takes payment right in Telegram, then tags the client.",
                     "Собирает контакты и принимает оплату прямо в Telegram, затем ставит клиенту тег.",
                     "Тамосҳоро ҷамъ оварда пардохтро дар Telegram қабул мекунад ва ба муштарӣ тег мегузорад."),
    "features": [L("Telegram Stars payment", "Оплата Telegram Stars", "Пардохт бо Telegram Stars"),
                 L("Phone share button", "Кнопка «поделиться номером»", "Тугмаи «фиристодани рақам»"),
                 L("Tags & leads", "Теги и заявки", "Тегҳо ва дархостҳо")],
    "keywords": {"pay", "payment", "paid", "sell", "consult", "оплат", "плат", "прода", "консультац", "stars"},
    "build": build_paid_service,
})
for _spec_template in SPEC_TEMPLATES:
    TEMPLATES.append({**{k: v for k, v in _spec_template.items() if k != "spec"}, "spec": _spec_template["spec"],
                      "build": (lambda lang, tpl=_spec_template: build_spec_template(tpl, lang))})
TEMPLATE_SLUGS = [t["slug"] for t in TEMPLATES]
_BY_SLUG = {t["slug"]: t for t in TEMPLATES}


def get_template(slug: str) -> dict | None:
    return _BY_SLUG.get(slug)


def template_graph(slug: str, language: str) -> dict:
    return _BY_SLUG[slug]["build"](language)


def template_extras(slug: str, language: str) -> dict:
    """AI instructions and FAQ bundled with a template (empty for hand-built templates)."""
    template = _BY_SLUG.get(slug)
    return spec_extras(template, language) if template and template.get("spec") else {"system_prompt": "", "faq": []}


def template_summary(template: dict, language: str) -> dict:
    return {
        "slug": template["slug"],
        "name": localized(template["name"], language),
        "description": localized(template["description"], language),
        "category": template["category"],
        "icon": template["icon"],
        "popular": template["popular"],
        "features": [localized(f, language) for f in template["features"]],
    }


def match_templates(text: str, limit: int = 3) -> list[dict]:
    low = (text or "").lower()
    # longer (more specific) keyword matches weigh more: "квартир" beats a generic "продаж"
    scored = [(sum(len(kw) for kw in t["keywords"] if kw in low), i, t) for i, t in enumerate(TEMPLATES)]
    ranked = [t for score, _, t in sorted(scored, key=lambda x: (-x[0], x[1])) if score > 0]
    return ranked[:limit]
