"""Industry templates described as bot *specs* (compiled by the same engine as the AI builder).

Every value can be an L(en, ru) pair. A template also carries FAQ and AI instructions, so a bot created from it
answers questions from day one.
"""
from __future__ import annotations

from apps.common.i18n import L, localized


def _loc(value, language: str):
    if isinstance(value, dict) and {"en", "ru"} <= set(value):
        return localized(value, language)
    if isinstance(value, dict):
        return {k: _loc(v, language) for k, v in value.items()}
    if isinstance(value, list):
        return [_loc(v, language) for v in value]
    return value


def _faq(*pairs):
    return [{"q": q, "a": a} for q, a in pairs]


SPEC_TEMPLATES = [
    {
        "slug": "beauty-salon", "category": "services", "icon": "scissors", "popular": True,
        "name": L("Beauty salon & barbershop", "Салон красоты и барбершоп", "Салони зебоӣ ва сартарошхона"),
        "description": L("Services with prices, online booking, promotions and a manager on request.",
                         "Услуги и цены, онлайн-запись, акции и связь с администратором.",
                         "Хизматҳо ва нархҳо, сабти онлайн, аксияҳо ва тамос бо маъмур."),
        "features": [L("Online booking", "Онлайн-запись", "Сабти онлайн"), L("Price list", "Прайс-лист", "Нархнома"), L("AI answers", "AI-ответы", "Посухҳои AI")],
        "keywords": {"salon", "beauty", "barber", "nail", "hair", "салон", "красот", "барбер", "маникюр", "стрижк", "бров", "ресниц"},
        "spec": {
            "welcome_message": L("Hi, {{first_name}}! 💇‍♀️ Welcome to our salon. Book a visit in 30 seconds right here.",
                                 "Здравствуйте, {{first_name}}! 💇‍♀️ Добро пожаловать в наш салон. Запишитесь за 30 секунд прямо здесь.",
                                 "Салом, {{first_name}}! 💇‍♀️ Ба салони мо хуш омадед. Дар 30 сония худи ҳамин ҷо сабт шавед."),
            "menu_prompt": L("What would you like to do? 👇", "Что вас интересует? 👇", "Чиро интихоб мекунед? 👇"),
            "system_prompt": L("You are a friendly beauty salon administrator. Help choose a service, explain the procedures "
                               "and suggest booking. Do not invent prices — use the knowledge base.",
                               "Ты дружелюбный администратор салона красоты. Помогай выбрать услугу, рассказывай о процедурах "
                               "и предлагай записаться. Не придумывай цены — используй базу знаний.",
                               "Ту маъмури меҳрубони салони зебоӣ ҳастӣ. Дар интихоби хизмат кӯмак кун, дар бораи равандҳо бигӯ ва сабтро пешниҳод намо. Нархҳоро бофта набарор — пойгоҳи донишро истифода бар."),
            "menu": [
                {"label": L("📅 Book a visit", "📅 Записаться", "📅 Сабт шудан"), "type": "booking",
                 "services": [L("Haircut", "Стрижка", "Мӯйсаргирӣ"), L("Coloring", "Окрашивание", "Рангкунӣ"), L("Manicure", "Маникюр", "Маникюр"),
                              L("Brows & lashes", "Брови и ресницы", "Абрӯ ва мижгон")]},
                {"label": L("💅 Prices", "💅 Прайс", "💅 Нархҳо"), "type": "info",
                 "content": L("Haircut — from [price]\nColoring — from [price]\nManicure — from [price]\n\nExact price depends on the master.",
                              "Стрижка — от [цена]\nОкрашивание — от [цена]\nМаникюр — от [цена]\n\nТочная цена зависит от мастера.",
                              "Мӯйсаргирӣ — аз [нарх]\nРангкунӣ — аз [нарх]\nМаникюр — аз [нарх]\n\nНархи дақиқ аз усто вобаста аст.")},
                {"label": L("🎁 Promotions", "🎁 Акции", "🎁 Аксияҳо"), "type": "info",
                 "content": L("🎉 −15% on your first visit with this bot!", "🎉 −15% на первый визит через этого бота!", "🎉 −15% барои ташрифи аввал тавассути ин бот!")},
                {"label": L("❓ Ask a question", "❓ Задать вопрос", "❓ Савол додан"), "type": "ai"},
                {"label": L("📍 Contacts", "📍 Контакты", "📍 Тамос"), "type": "contact",
                 "content": L("📍 [address]\n🕘 Daily 9:00–21:00\n📞 [phone]", "📍 [адрес]\n🕘 Ежедневно 9:00–21:00\n📞 [телефон]", "📍 [суроға]\n🕘 Ҳар рӯз 9:00–21:00\n📞 [телефон]")},
                {"label": L("👩‍💼 Administrator", "👩‍💼 Администратор", "👩‍💼 Маъмур"), "type": "handoff"},
            ],
            "faq": _faq(
                (L("Can I cancel or move my booking?", "Можно перенести или отменить запись?", "Оё сабтро кӯчондан ё бекор кардан мумкин аст?"),
                 L("Yes — write to us at least 3 hours in advance.", "Да — напишите нам минимум за 3 часа.", "Бале — ҳадди ақал 3 соат пеш ба мо нависед.")),
                (L("Do you accept cards?", "Принимаете карты?", "Корт қабул мекунед?"), L("Yes, cards and cash.", "Да, карты и наличные.", "Бале, корт ва нақд.")),
            ),
        },
    },
    {
        "slug": "auto-service", "category": "services", "icon": "wrench", "popular": False,
        "name": L("Car service", "Автосервис", "Хизматрасонии мошин"),
        "description": L("Repair booking, price estimates, request a call-back and AI answers about services.",
                         "Запись на ремонт, примерные цены, обратный звонок и AI-ответы об услугах.",
                         "Сабт ба таъмир, нархҳои тахминӣ, занги бозгашт ва посухҳои AI."),
        "features": [L("Repair booking", "Запись на ремонт", "Сабт ба таъмир"), L("Cost estimate", "Расчёт стоимости", "Ҳисоби арзиш"), L("Call-back", "Обратный звонок", "Занги бозгашт")],
        "keywords": {"car", "auto", "repair", "tire", "garage", "авто", "машин", "ремонт", "шиномонтаж", "сто", "автосервис"},
        "spec": {
            "welcome_message": L("Hello, {{first_name}}! 🚗 We'll get your car back on the road. Book a repair or ask a question.",
                                 "Здравствуйте, {{first_name}}! 🚗 Вернём вашу машину в строй. Запишитесь на ремонт или задайте вопрос.",
                                 "Салом, {{first_name}}! 🚗 Мошинатонро ба кор бармегардонем. Ба таъмир сабт шавед ё савол диҳед."),
            "system_prompt": L("You are a car service advisor. Ask about the car model and symptoms, explain likely causes "
                               "carefully and always suggest a diagnostic visit. Never promise exact prices.",
                               "Ты консультант автосервиса. Уточняй марку машины и симптомы, осторожно объясняй возможные причины "
                               "и всегда предлагай диагностику. Не обещай точных цен.",
                               "Ту мушовири автосервис ҳастӣ. Тамғаи мошин ва нишонаҳоро пурс, сабабҳои эҳтимолиро фаҳмон ва ташхисро пешниҳод кун. Нархи дақиқ ваъда надеҳ."),
            "menu": [
                {"label": L("🔧 Book a repair", "🔧 Записаться на ремонт", "🔧 Сабт ба таъмир"), "type": "booking",
                 "services": [L("Diagnostics", "Диагностика", "Ташхис"), L("Oil change", "Замена масла", "Ивази равған"), L("Tire fitting", "Шиномонтаж", "Таъмири чарх"),
                              L("Brakes", "Тормоза", "Тормоз"), L("Other repair", "Другой ремонт", "Таъмири дигар")]},
                {"label": L("💰 Estimate cost", "💰 Узнать стоимость", "💰 Фаҳмидани нарх"), "type": "lead", "fields": ["name", "phone", "comment"],
                 "content": L("Thanks! A master will call you with an estimate 📞", "Спасибо! Мастер перезвонит с оценкой стоимости 📞", "Ташаккур! Усто бо ҳисоби нарх занг мезанад 📞")},
                {"label": L("🤖 Describe the problem", "🤖 Описать проблему", "🤖 Тавсифи мушкилот"), "type": "ai"},
                {"label": L("📍 Address & hours", "📍 Адрес и график", "📍 Суроға ва соат"), "type": "contact",
                 "content": L("📍 [address]\n🕘 Mon–Sat 8:00–20:00", "📍 [адрес]\n🕘 Пн–Сб 8:00–20:00", "📍 [суроға]\n🕘 Дш–Шн 8:00–20:00")},
            ],
            "faq": _faq(
                (L("How long does diagnostics take?", "Сколько длится диагностика?", "Ташхис чанд вақт мегирад?"), L("Usually 30–60 minutes.", "Обычно 30–60 минут.", "Одатан 30–60 дақиқа.")),
                (L("Do you give a warranty?", "Даёте гарантию?", "Кафолат медиҳед?"), L("Yes, on all work and parts.", "Да, на все работы и запчасти.", "Бале, ба ҳамаи корҳо ва қисмҳо.")),
            ),
        },
    },
    {
        "slug": "real-estate", "category": "sales", "icon": "home", "popular": True,
        "name": L("Real estate agency", "Агентство недвижимости", "Агентии амволи ғайриманқул"),
        "description": L("A quiz selects property by type, rooms and budget and sends you a qualified lead.",
                         "Квиз подбирает объект по типу, комнатам и бюджету и присылает квалифицированную заявку.",
                         "Квиз амволро аз рӯи намуд, ҳуҷра ва буҷет интихоб карда дархости тайёр мефиристад."),
        "features": [L("Property quiz", "Квиз-подбор", "Интихоби квиз"), L("Hot leads", "Горячие заявки", "Дархостҳои гарм"), L("AI consultant", "AI-консультант", "Мушовири AI")],
        "keywords": {"real estate", "apartment", "property", "rent", "недвиж", "квартир", "аренд", "риелт", "жиль", "дом"},
        "spec": {
            "welcome_message": L("Hi, {{first_name}}! 🏡 I'll help you find the right property in a minute.",
                                 "Здравствуйте, {{first_name}}! 🏡 Помогу подобрать подходящий объект за минуту.",
                                 "Салом, {{first_name}}! 🏡 Дар як дақиқа амволи мувофиқро интихоб мекунем."),
            "system_prompt": L("You are a real estate consultant. Ask about budget, area and timing, explain the buying/renting "
                               "process and offer the selection quiz.",
                               "Ты консультант по недвижимости. Уточняй бюджет, район и сроки, объясняй процесс покупки/аренды "
                               "и предлагай пройти подбор.",
                               "Ту мушовири амволи ғайриманқул ҳастӣ. Буҷет, минтақа ва мӯҳлатро пурс, раванди харид ё иҷораро фаҳмон."),
            "menu": [
                {"label": L("🔎 Find a property", "🔎 Подобрать объект", "🔎 Интихоби амвол"), "type": "quiz",
                 "questions": [
                     {"question": L("What are you looking for?", "Что вы ищете?", "Чӣ меҷӯед?"),
                      "options": [L("Buy", "Купить", "Харидан"), L("Rent", "Снять", "Иҷора"), L("Sell", "Продать", "Фурӯхтан")]},
                     {"question": L("How many rooms?", "Сколько комнат?", "Чанд ҳуҷра?"), "options": ["1", "2", "3", "4+"]},
                     {"question": L("Your budget?", "Ваш бюджет?", "Буҷети шумо?"),
                      "options": [L("Up to $50k", "До $50 тыс.", "То $50 ҳаз."), L("$50–100k", "$50–100 тыс.", "$50–100 ҳаз."), L("$100k+", "$100 тыс.+", "$100 ҳаз.+")]},
                 ],
                 "content": L("3 quick questions and we'll send you matching options 🏠", "3 быстрых вопроса — и пришлём подходящие варианты 🏠", "3 саволи зуд — ва вариантҳои мувофиқро мефиристем 🏠")},
                {"label": L("💬 Ask an expert", "💬 Вопрос эксперту", "💬 Савол ба коршинос"), "type": "ai"},
                {"label": L("📞 Call me back", "📞 Перезвоните мне", "📞 Ба ман занг занед"), "type": "lead", "fields": ["name", "phone"]},
                {"label": L("👩‍💼 Agent", "👩‍💼 Агент", "👩‍💼 Агент"), "type": "handoff"},
            ],
            "lead_success": L("Thank you! An agent will send you options today ✅", "Спасибо! Агент пришлёт варианты сегодня ✅", "Ташаккур! Агент имрӯз вариантҳоро мефиристад ✅"),
        },
    },
    {
        "slug": "fitness-club", "category": "services", "icon": "dumbbell", "popular": False,
        "name": L("Fitness club", "Фитнес-клуб", "Фитнес-клуб"),
        "description": L("Membership plans, free trial class, schedule and an AI coach.",
                         "Абонементы, бесплатная пробная тренировка, расписание и AI-тренер.",
                         "Абонементҳо, машқи озмоишии ройгон, ҷадвал ва мураббии AI."),
        "features": [L("Membership catalog", "Каталог абонементов", "Феҳристи абонементҳо"), L("Trial booking", "Запись на пробное", "Сабт ба машқи ройгон"), L("AI coach", "AI-тренер", "Мураббии AI")],
        "keywords": {"fitness", "gym", "sport", "yoga", "фитнес", "спорт", "трениров", "зал", "йог", "абонемент"},
        "spec": {
            "welcome_message": L("Hey, {{first_name}}! 💪 Ready to start? Your first class is free.",
                                 "Привет, {{first_name}}! 💪 Готовы начать? Первая тренировка — бесплатно.",
                                 "Салом, {{first_name}}! 💪 Барои оғоз омодаед? Машқи аввал — ройгон."),
            "system_prompt": L("You are a motivating fitness club manager and coach. Give safe general advice, recommend "
                               "a trial class and suitable memberships.",
                               "Ты мотивирующий менеджер и тренер фитнес-клуба. Давай безопасные общие советы, предлагай "
                               "пробную тренировку и подходящий абонемент.",
                               "Ту мураббӣ ва менеҷери фитнес-клуб ҳастӣ. Маслиҳатҳои бехатари умумӣ деҳ ва машқи озмоиширо пешниҳод кун."),
            "menu": [
                {"label": L("🎟 Memberships", "🎟 Абонементы", "🎟 Абонементҳо"), "type": "catalog", "checkout": "lead",
                 "products": [
                     {"name": L("Month unlimited", "Месяц безлимит", "Моҳи бемаҳдуд"), "price": 30, "currency": "USD",
                      "description": L("Gym + group classes", "Зал + групповые занятия", "Толор + машқҳои гурӯҳӣ")},
                     {"name": L("3 months", "3 месяца", "3 моҳ"), "price": 80, "currency": "USD", "description": L("Best value", "Самый выгодный", "Беҳтарин интихоб")},
                     {"name": L("Personal training", "Персональная тренировка", "Машқи инфиродӣ"), "price": 15, "currency": "USD",
                      "description": L("One session with a coach", "Одно занятие с тренером", "Як машқ бо мураббӣ")},
                 ]},
                {"label": L("🆓 Free trial class", "🆓 Пробная тренировка", "🆓 Машқи ройгон"), "type": "booking",
                 "services": [L("Gym", "Тренажёрный зал", "Толори машқ"), L("Yoga", "Йога", "Йога"), L("Boxing", "Бокс", "Бокс")]},
                {"label": L("🗓 Schedule", "🗓 Расписание", "🗓 Ҷадвал"), "type": "info",
                 "content": L("Mon–Fri 7:00–23:00\nSat–Sun 9:00–21:00", "Пн–Пт 7:00–23:00\nСб–Вс 9:00–21:00", "Дш–Ҷм 7:00–23:00\nШн–Як 9:00–21:00")},
                {"label": L("🤖 AI coach", "🤖 AI-тренер", "🤖 Мураббии AI"), "type": "ai"},
            ],
        },
    },
    {
        "slug": "hotel", "category": "services", "icon": "bed", "popular": False,
        "name": L("Hotel & guest house", "Отель и гостевой дом", "Меҳмонхона"),
        "description": L("Room booking requests, rooms and prices, an AI concierge and contacts.",
                         "Заявки на бронирование, номера и цены, AI-консьерж и контакты.",
                         "Дархост барои брон, ҳуҷраҳо ва нархҳо, консйержи AI ва тамос."),
        "features": [L("Booking request", "Заявка на бронь", "Дархости брон"), L("Rooms", "Номера", "Ҳуҷраҳо"), L("AI concierge", "AI-консьерж", "Консйержи AI")],
        "keywords": {"hotel", "hostel", "room", "guest", "отел", "гостиниц", "хостел", "номер", "гостев"},
        "spec": {
            "welcome_message": L("Welcome, {{first_name}}! 🏨 Book a room or ask our concierge anything.",
                                 "Добро пожаловать, {{first_name}}! 🏨 Забронируйте номер или спросите консьержа о чём угодно.",
                                 "Хуш омадед, {{first_name}}! 🏨 Ҳуҷра брон кунед ё аз консйержи AI пурсед."),
            "system_prompt": L("You are a hotel concierge: polite, helpful, knows check-in rules, services and local tips.",
                               "Ты консьерж отеля: вежливый, внимательный, знаешь правила заселения, услуги и советы по городу.",
                               "Ту консйержи меҳмонхона ҳастӣ: боадаб, меҳрубон, қоидаҳои воридшавӣ ва хизматҳоро медонӣ."),
            "menu": [
                {"label": L("🛏 Book a room", "🛏 Забронировать", "🛏 Брон кардан"), "type": "lead", "fields": ["date", "guests", "name", "phone"],
                 "content": L("Thank you! We'll confirm availability within 15 minutes ✅", "Спасибо! Подтвердим наличие мест в течение 15 минут ✅", "Ташаккур! Дар давоми 15 дақиқа мавҷудияти ҷойро тасдиқ мекунем ✅")},
                {"label": L("🏷 Rooms & prices", "🏷 Номера и цены", "🏷 Ҳуҷраҳо ва нархҳо"), "type": "info",
                 "content": L("Standard — from [price]/night\nDeluxe — from [price]/night\nBreakfast included ☕",
                              "Стандарт — от [цена]/ночь\nДелюкс — от [цена]/ночь\nЗавтрак включён ☕",
                              "Стандарт — аз [нарх]/шаб\nДелюкс — аз [нарх]/шаб\nНаҳорӣ дохил аст ☕")},
                {"label": L("🛎 Concierge", "🛎 Консьерж", "🛎 Консйерж"), "type": "ai"},
                {"label": L("📍 How to get here", "📍 Как добраться", "📍 Чӣ тавр расидан"), "type": "contact",
                 "content": L("📍 [address]\nCheck-in 14:00 · Check-out 12:00", "📍 [адрес]\nЗаезд 14:00 · Выезд 12:00", "📍 [суроға]\nВоридшавӣ 14:00 · Баромад 12:00")},
            ],
        },
    },
    {
        "slug": "flower-shop", "category": "ecommerce", "icon": "flower", "popular": False,
        "name": L("Flowers & gifts delivery", "Доставка цветов и подарков", "Расонидани гул ва тӯҳфаҳо"),
        "description": L("A bouquet catalog with prices, delivery order form and an AI florist.",
                         "Каталог букетов с ценами, оформление доставки и AI-флорист.",
                         "Феҳристи гулдастаҳо бо нархҳо, фармоиши расонидан ва флористи AI."),
        "features": [L("Product catalog", "Каталог товаров", "Феҳристи молҳо"), L("Delivery order", "Заказ с доставкой", "Фармоиш бо расонидан"), L("AI florist", "AI-флорист", "Флористи AI")],
        "keywords": {"flower", "gift", "bouquet", "delivery", "цвет", "букет", "подар", "флорист"},
        "spec": {
            "welcome_message": L("Hi, {{first_name}}! 💐 Fresh bouquets with delivery in 2 hours.",
                                 "Здравствуйте, {{first_name}}! 💐 Свежие букеты с доставкой за 2 часа.",
                                 "Салом, {{first_name}}! 💐 Гулдастаҳои тару тоза бо расонидан дар 2 соат."),
            "system_prompt": L("You are a florist: help pick a bouquet for the occasion and budget, suggest a card text.",
                               "Ты флорист: помогай подобрать букет под повод и бюджет, предлагай текст открытки.",
                               "Ту флорист ҳастӣ: дар интихоби гулдаста ва навиштани табрикнома кӯмак кун."),
            "menu": [
                {"label": L("💐 Bouquets", "💐 Букеты", "💐 Гулдастаҳо"), "type": "catalog", "checkout": "lead",
                 "products": [
                     {"name": L("15 red roses", "15 красных роз", "15 садбарги сурх"), "price": 35, "currency": "USD"},
                     {"name": L("Spring tulips", "Весенние тюльпаны", "Лолаҳои баҳорӣ"), "price": 25, "currency": "USD"},
                     {"name": L("Author's bouquet", "Авторский букет", "Гулдастаи муаллифӣ"), "price": 50, "currency": "USD",
                      "description": L("Florist's choice", "На выбор флориста", "Бо интихоби флорист")},
                 ]},
                {"label": L("🚚 Delivery", "🚚 Доставка", "🚚 Расонидан"), "type": "info",
                 "content": L("Delivery across the city in 2 hours. Free from [amount].", "Доставка по городу за 2 часа. Бесплатно от [сумма].", "Расонидан дар шаҳр дар 2 соат. Аз [маблағ] ройгон.")},
                {"label": L("🌸 Help me choose", "🌸 Помогите выбрать", "🌸 Ба ман интихоб кунед"), "type": "ai"},
            ],
        },
    },
    {
        "slug": "travel-agency", "category": "sales", "icon": "plane", "popular": False,
        "name": L("Travel agency", "Турагентство", "Оҷонсии сайёҳӣ"),
        "description": L("A tour selection quiz, hot deals and an AI travel consultant.",
                         "Квиз-подбор тура, горящие предложения и AI-консультант по путешествиям.",
                         "Интихоби сафар бо квиз, пешниҳодҳои гарм ва мушовири сайёҳии AI."),
        "features": [L("Tour quiz", "Подбор тура", "Интихоби сафар"), L("Hot deals", "Горящие туры", "Сафарҳои гарм"), L("AI consultant", "AI-консультант", "Мушовири AI")],
        "keywords": {"travel", "tour", "trip", "vacation", "тур", "путеше", "отдых", "путёвк", "виза"},
        "spec": {
            "welcome_message": L("Hi, {{first_name}}! ✈️ Let's find your perfect trip.", "Привет, {{first_name}}! ✈️ Подберём идеальное путешествие.", "Салом, {{first_name}}! ✈️ Сафари беҳтаринро интихоб мекунем."),
            "system_prompt": L("You are a travel consultant: ask about dates, budget and travel style, suggest destinations.",
                               "Ты турконсультант: уточняй даты, бюджет и формат отдыха, предлагай направления.",
                               "Ту мушовири сайёҳӣ ҳастӣ: сана, буҷет ва шакли истироҳатро пурс, самтҳо пешниҳод кун."),
            "menu": [
                {"label": L("🌍 Find a tour", "🌍 Подобрать тур", "🌍 Интихоби сафар"), "type": "quiz",
                 "questions": [
                     {"question": L("What kind of trip?", "Какой отдых хотите?", "Чӣ гуна истироҳат мехоҳед?"),
                      "options": [L("Beach", "Пляж", "Соҳил"), L("Sightseeing", "Экскурсии", "Экскурсия"), L("Mountains", "Горы", "Кӯҳҳо")]},
                     {"question": L("How many travellers?", "Сколько путешественников?", "Чанд нафар мераванд?"), "options": ["1", "2", "3-4", "5+"]},
                     {"question": L("Budget per person?", "Бюджет на человека?", "Буҷет барои як нафар?"),
                      "options": [L("Up to $500", "До $500", "То $500"), L("$500–1500", "$500–1500", "$500–1500"), L("$1500+", "$1500+", "$1500+")]},
                 ]},
                {"label": L("🔥 Hot deals", "🔥 Горящие туры", "🔥 Сафарҳои гарм"), "type": "info",
                 "content": L("Ask us for this week's hot deals — prices change daily!", "Спросите горящие туры этой недели — цены меняются каждый день!", "Сафарҳои гарми ин ҳафтаро пурсед — нархҳо ҳар рӯз тағйир меёбанд!")},
                {"label": L("💬 Ask a question", "💬 Задать вопрос", "💬 Савол додан"), "type": "ai"},
                {"label": L("👩‍💼 Manager", "👩‍💼 Менеджер", "👩‍💼 Менеҷер"), "type": "handoff"},
            ],
            "lead_success": L("Great! A manager will send 3 best options today ✈️", "Отлично! Менеджер пришлёт 3 лучших варианта сегодня ✈️", "Олӣ! Менеҷер имрӯз 3 варианти беҳтаринро мефиристад ✈️"),
        },
    },
    {
        "slug": "hr-recruiting", "category": "business", "icon": "briefcase", "popular": False,
        "name": L("HR & recruiting", "HR и найм сотрудников", "HR ва қабули кормандон"),
        "description": L("Vacancies, a candidate screening quiz and an AI that answers questions about the company.",
                         "Вакансии, квиз-отбор кандидатов и AI, который отвечает на вопросы о компании.",
                         "Ҷойҳои холӣ, квизи интихоби номзадҳо ва AI-ассистенти ширкат."),
        "features": [L("Candidate quiz", "Квиз для кандидатов", "Квиз барои номзадҳо"), L("Vacancies", "Вакансии", "Ҷойҳои холӣ"), L("AI HR assistant", "AI-HR-ассистент", "AI-ассистенти HR")],
        "keywords": {"hr", "job", "vacancy", "hiring", "recruit", "ваканс", "работ", "найм", "кадр", "резюме", "сотрудник"},
        "spec": {
            "welcome_message": L("Hi, {{first_name}}! 👋 Looking for a job with us? Let's get started.",
                                 "Здравствуйте, {{first_name}}! 👋 Хотите работать у нас? Давайте начнём.",
                                 "Салом, {{first_name}}! 👋 Мехоҳед дар ширкати мо кор кунед? Биёед оғоз кунем."),
            "system_prompt": L("You are an HR assistant: describe the company, working conditions and the hiring process politely.",
                               "Ты HR-ассистент: вежливо рассказывай о компании, условиях работы и этапах найма.",
                               "Ту ассистенти HR ҳастӣ: дар бораи ширкат, шароити кор ва марҳилаҳои қабул боадабона маълумот деҳ."),
            "menu": [
                {"label": L("📋 Vacancies", "📋 Вакансии", "📋 Ҷойҳои холӣ"), "type": "info",
                 "content": L("• Sales manager\n• Operator\n• Courier\n\nDetails: [link]", "• Менеджер по продажам\n• Оператор\n• Курьер\n\nПодробнее: [ссылка]", "• Менеҷери фурӯш\n• Оператор\n• Хаткашон\n\nМуфассал: [пайванд]")},
                {"label": L("✍️ Apply", "✍️ Откликнуться", "✍️ Дархост фиристодан"), "type": "quiz",
                 "questions": [
                     {"question": L("Which position?", "На какую позицию?", "Ба кадом вазифа?"),
                      "options": [L("Sales manager", "Менеджер по продажам", "Менеҷери фурӯш"), L("Operator", "Оператор", "Оператор"), L("Courier", "Курьер", "Хаткашон")]},
                     {"question": L("Your experience?", "Ваш опыт?", "Таҷрибаи шумо?"),
                      "options": [L("No experience", "Без опыта", "Бе таҷриба"), L("Up to 1 year", "До 1 года", "То 1 сол"), L("1–3 years", "1–3 года", "1–3 сол"), L("3+ years", "3+ года", "3+ сол")]},
                     {"question": L("Preferred schedule?", "Удобный график?", "Реҷаи муносиб?"),
                      "options": [L("Full-time", "Полный день", "Рӯзи пурра"), L("Part-time", "Частичная занятость", "Қисми рӯз"), L("Remote", "Удалённо", "Фосилавӣ")]},
                 ]},
                {"label": L("❓ About the company", "❓ О компании", "❓ Дар бораи ширкат"), "type": "ai"},
            ],
            "lead_success": L("Thank you! HR will contact you within 2 days 🙌", "Спасибо! HR свяжется с вами в течение 2 дней 🙌", "Ташаккур! HR дар давоми 2 рӯз бо шумо тамос мегирад 🙌"),
        },
    },
    {
        "slug": "event-tickets", "category": "commerce", "icon": "ticket", "popular": False,
        "name": L("Event & tickets", "Мероприятие и билеты", "Чорабинӣ ва чиптаҳо"),
        "description": L("Program, ticket sales with Telegram Stars, registration and AI answers for guests.",
                         "Программа, продажа билетов за Telegram Stars, регистрация и AI-ответы гостям.",
                         "Барнома, фурӯши чипта бо Telegram Stars, сабти ном ва посухҳои AI ба меҳмонон."),
        "features": [L("Ticket sales", "Продажа билетов", "Фурӯши чипта"), L("Registration", "Регистрация", "Сабти ном"), L("Program", "Программа", "Барнома")],
        "keywords": {"event", "ticket", "conference", "concert", "мероприят", "билет", "конференц", "концерт", "вебинар", "ивент"},
        "spec": {
            "welcome_message": L("Hi, {{first_name}}! 🎤 Everything about the event is here: program, tickets and registration.",
                                 "Привет, {{first_name}}! 🎤 Всё о мероприятии здесь: программа, билеты и регистрация.",
                                 "Салом, {{first_name}}! 🎤 Ҳама чиз дар бораи чорабинӣ ин ҷост: барнома, чиптаҳо ва сабти ном."),
            "system_prompt": L("You are the event assistant: answer about the program, venue, tickets and timing.",
                               "Ты ассистент мероприятия: отвечай о программе, месте проведения, билетах и времени.",
                               "Ту ассистенти чорабинӣ ҳастӣ: дар бораи барнома, макон, чиптаҳо ва вақт посух деҳ."),
            "menu": [
                {"label": L("🎟 Buy a ticket", "🎟 Купить билет", "🎟 Хариди чипта"), "type": "catalog", "checkout": "payment",
                 "products": [
                     {"name": L("Standard ticket", "Стандартный билет", "Чиптаи стандартӣ"), "price": 250, "currency": "XTR"},
                     {"name": L("VIP ticket", "VIP-билет", "Чиптаи VIP"), "price": 750, "currency": "XTR",
                      "description": L("Front rows + networking dinner", "Первые ряды + нетворкинг-ужин", "Қаторҳои пеш + зиёфати нетворкинг")},
                 ]},
                {"label": L("📝 Free registration", "📝 Бесплатная регистрация", "📝 Сабти номи ройгон"), "type": "lead", "fields": ["name", "phone", "email"]},
                {"label": L("🗓 Program", "🗓 Программа", "🗓 Барнома"), "type": "info",
                 "content": L("10:00 Opening\n11:00 Talks\n14:00 Workshops\n18:00 Networking", "10:00 Открытие\n11:00 Доклады\n14:00 Мастер-классы\n18:00 Нетворкинг", "10:00 Ифтитоҳ\n11:00 Маърӯзаҳо\n14:00 Коргоҳҳо\n18:00 Нетворкинг")},
                {"label": L("❓ Questions", "❓ Вопросы", "❓ Саволҳо"), "type": "ai"},
            ],
        },
    },
    {
        "slug": "consulting", "category": "business", "icon": "scale", "popular": False,
        "name": L("Legal & consulting", "Юридические и консалтинговые услуги", "Хизматрасонии ҳуқуқӣ ва консалтинг"),
        "description": L("Consultation booking, a paid express consultation and AI answers to common questions.",
                         "Запись на консультацию, платная экспресс-консультация и AI-ответы на частые вопросы.",
                         "Сабт ба машварат, экспресс-машварати пулакӣ ва посухҳои AI ба саволҳои маъмул."),
        "features": [L("Consultation booking", "Запись на консультацию", "Сабт ба машварат"), L("Paid consultation", "Платная консультация", "Машварати пулакӣ"),
                     L("AI pre-qualification", "AI-предквалификация", "Баҳодиҳии AI")],
        "keywords": {"lawyer", "legal", "consult", "accounting", "юрист", "юридич", "консалт", "бухгалт", "адвокат", "налог"},
        "spec": {
            "welcome_message": L("Hello, {{first_name}}! ⚖️ Professional advice without queues.",
                                 "Здравствуйте, {{first_name}}! ⚖️ Профессиональная консультация без очередей.",
                                 "Салом, {{first_name}}! ⚖️ Машварати касбӣ бидуни навбат."),
            "system_prompt": L("You are a consulting firm assistant: clarify the client's situation, give general information "
                               "only (not legal advice) and offer a consultation.",
                               "Ты ассистент консалтинговой компании: уточняй ситуацию клиента, давай только общую информацию "
                               "(не юридическое заключение) и предлагай консультацию.",
                               "Ту ассистенти ширкати консалтингӣ ҳастӣ: вазъияти муштариро пурс, маълумоти умумӣ деҳ ва машварат пешниҳод кун."),
            "menu": [
                {"label": L("📅 Book a consultation", "📅 Записаться на консультацию", "📅 Сабт ба машварат"), "type": "booking",
                 "services": [L("Business", "Бизнес", "Тиҷорат"), L("Family", "Семейное право", "Ҳуқуқи оилавӣ"), L("Taxes", "Налоги", "Андозҳо"), L("Other", "Другое", "Дигар")]},
                {"label": L("⚡ Express consultation", "⚡ Экспресс-консультация", "⚡ Экспресс-машварат"), "type": "payment",
                 "title": L("Express consultation", "Экспресс-консультация", "Экспресс-машварат"), "amount": 300, "currency": "XTR",
                 "content": L("30 minutes online with an expert", "30 минут онлайн с экспертом", "30 дақиқа онлайн бо коршинос")},
                {"label": L("❓ Common questions", "❓ Частые вопросы", "❓ Саволҳои маъмул"), "type": "ai"},
                {"label": L("👩‍💼 Speak to an expert", "👩‍💼 Связаться с экспертом", "👩‍💼 Тамос бо коршинос"), "type": "handoff"},
            ],
        },
    },
]


def build_spec_template(template: dict, language: str) -> dict:
    from apps.ai.builder import compile_spec, normalize_spec

    spec = _loc({"name": template["name"], **template["spec"]}, language)
    return compile_spec(normalize_spec(spec, language), language)


def spec_extras(template: dict, language: str) -> dict:
    """AI instructions and FAQ that come with a spec template."""
    spec = _loc(template.get("spec") or {}, language)
    return {"system_prompt": spec.get("system_prompt", ""), "faq": spec.get("faq", [])}
