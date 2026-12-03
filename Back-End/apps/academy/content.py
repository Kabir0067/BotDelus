"""Built-in BotDelus Academy curriculum (English / Russian / Tajik)."""
from apps.common.i18n import L


def q(question, options, answer):
    return {"question": question, "options": options, "answer": answer}


COURSES = [
    {
        "slug": "botdelus-basics", "level": "beginner", "icon": "rocket", "color": "#5b4cf0", "order": 1,
        "title": L("BotDelus basics", "Основы BotDelus", "Асосҳои BotDelus"),
        "description": L("Create, test and publish your first bot in 15 minutes.",
                         "Создайте, протестируйте и опубликуйте первого бота за 15 минут.",
                         "Аввалин боти худро дар 15 дақиқа созед, санҷед ва нашр кунед."),
        "lessons": [
            {
                "slug": "what-is-a-chatbot", "minutes": 4,
                "title": L("What is a chatbot and why you need one", "Что такое чат-бот и зачем он нужен",
                           "Чат-бот чист ва чаро он лозим аст"),
                "summary": L("How bots save time and bring clients.", "Как боты экономят время и приводят клиентов.",
                             "Чӣ гуна ботҳо вақтро сарфа карда муштариён меоранд."),
                "content": L(
                    "## A chatbot is your employee that never sleeps\n\nA chatbot is a program that talks to people in "
                    "Telegram or on your website. It answers questions, takes orders, books appointments and collects "
                    "contacts — **24/7, instantly and without mistakes**.\n\n### What a bot can do for a business\n"
                    "1. **Answer typical questions** — prices, address, opening hours.\n2. **Collect leads** — name and "
                    "phone of interested clients.\n3. **Take bookings and orders.**\n4. **Hand over to a human** when "
                    "the question is complex.\n\n### Why it pays off\nPeople expect an answer within minutes. A bot "
                    "replies in a second, so fewer clients leave for competitors.\n\n> 💡 Tip: start with one simple "
                    "goal, for example “collect requests”, and improve the bot step by step.",
                    "## Чат-бот — сотрудник, который никогда не спит\n\nЧат-бот — это программа, которая общается с "
                    "людьми в Telegram или на сайте. Он отвечает на вопросы, принимает заказы, записывает на приём и "
                    "собирает контакты — **24/7, мгновенно и без ошибок**.\n\n### Что бот может сделать для бизнеса\n"
                    "1. **Отвечать на типовые вопросы** — цены, адрес, часы работы.\n2. **Собирать заявки** — имя и "
                    "телефон заинтересованных клиентов.\n3. **Принимать записи и заказы.**\n4. **Передавать диалог "
                    "человеку**, если вопрос сложный.\n\n### Почему это выгодно\nЛюди ждут ответа в течение нескольких "
                    "минут. Бот отвечает за секунду, поэтому меньше клиентов уходит к конкурентам.\n\n> 💡 Совет: "
                    "начните с одной простой цели, например «собирать заявки», и улучшайте бота постепенно.",
                    "## Чат-бот — кормандест, ки ҳеҷ гоҳ хоб намекунад\n\nЧат-бот барномаест, ки дар Telegram ё дар "
                    "сомона бо одамон сӯҳбат мекунад. Он ба саволҳо посух медиҳад, фармоиш мегирад, қабул сабт мекунад "
                    "ва тамосҳоро ҷамъ меорад — **24/7, фавран ва бе хато**.\n\n### Бот барои тиҷорат чӣ кор карда метавонад\n"
                    "1. **Ба саволҳои маъмулӣ посух медиҳад** — нархҳо, суроға, соати корӣ.\n2. **Дархостҳо мегирад** — "
                    "ном ва телефони муштариён.\n3. **Брон ва фармоиш қабул мекунад.**\n4. **Сӯҳбатро ба инсон месупорад**, "
                    "вақте савол душвор аст.\n\n### Чаро ин фоидаовар аст\nМуштариён дар чанд дақиқа посух интизор мешаванд. "
                    "Бот дар як сония ҷавоб медиҳад ва муштариён ба рақибон намераванд.\n\n> 💡 Маслиҳат: бо як ҳадафи сода "
                    "оғоз кунед, масалан «ҷамъоварии дархостҳо», ва ботро тадриҷан беҳтар намоед."),
                "quiz": [
                    q(L("What is the main advantage of a bot?", "Главное преимущество бота?", "Бартарии асосии бот кадом аст?"),
                      [L("It answers instantly 24/7", "Отвечает мгновенно 24/7", "Дарҳол 24/7 посух медиҳад"),
                       L("It replaces all staff", "Заменяет весь персонал", "Тамоми кормандонро иваз мекунад"),
                       L("It works only on weekdays", "Работает только в будни", "Танҳо рӯзҳои корӣ кор мекунад")], 0),
                    q(L("What should you do when a question is too complex for the bot?",
                        "Что делать, если вопрос слишком сложный для бота?",
                        "Агар савол барои бот хеле душвор бошад, чӣ бояд кард?"),
                      [L("Ignore the client", "Игнорировать клиента", "Муштариро нодида гирифтан"),
                       L("Hand over to a human", "Передать человеку", "Ба инсон супоридан"),
                       L("Delete the chat", "Удалить чат", "Чатро нест кардан")], 1),
                ],
            },
            {
                "slug": "first-bot", "minutes": 5,
                "title": L("Create your first bot in 5 minutes", "Создайте первого бота за 5 минут",
                           "Аввалин боти худро дар 5 дақиқа созед"),
                "summary": L("Magic AI builder, templates and the playground.", "AI-конструктор, шаблоны и тест-площадка.",
                             "Созандаи ҷодугарии AI, қолабҳо ва майдони санҷиш."),
                "content": L(
                    "## Three ways to create a bot\n\n**1. Magic AI builder (recommended).** Click **Create bot → Magic "
                    "builder** and describe your business, e.g. *“Coffee shop in the city centre: menu, table booking "
                    "and delivery”*. BotDelus AI builds the menu, texts, FAQ and lead forms.\n\n**2. Template.** Pick a "
                    "ready scenario: support, restaurant, store, appointments and more.\n\n**3. From scratch.** Open "
                    "the visual builder and connect blocks yourself.\n\n### Test before publishing\nOpen the "
                    "**Playground** and chat with your bot right in the browser. You will see which block works at each "
                    "step.\n\n### Edit texts in one click\nSelect a block and use **AI tools**: *Improve*, *Shorten*, "
                    "*Translate*, *Add emoji*.",
                    "## Три способа создать бота\n\n**1. Магический AI-конструктор (рекомендуем).** Нажмите **Создать "
                    "бота → AI-конструктор** и опишите бизнес, например: *«Кофейня в центре города: меню, бронь столов "
                    "и доставка»*. BotDelus AI соберёт меню, тексты, FAQ и формы заявок.\n\n**2. Шаблон.** Выберите "
                    "готовый сценарий: поддержка, ресторан, магазин, запись на приём и другие.\n\n**3. С нуля.** "
                    "Откройте визуальный конструктор и соедините блоки сами.\n\n### Проверьте до публикации\nОткройте "
                    "**Тест-площадку** и пообщайтесь с ботом прямо в браузере. Вы увидите, какой блок срабатывает на "
                    "каждом шаге.\n\n### Редактируйте тексты в один клик\nВыберите блок и используйте **AI-инструменты**: "
                    "*Улучшить*, *Сократить*, *Перевести*, *Добавить эмодзи*.",
                    "## Се роҳи сохтани бот\n\n**1. Созандаи ҷодугарии AI (тавсия дода мешавад).** **Сохтани бот → "
                    "Созандаи AI**-ро пахш карда тиҷоратро тавсиф кунед, масалан: *«Қаҳвахона дар маркази шаҳр: меню, "
                    "брони миз ва расонидан»*. BotDelus AI меню, матнҳо, FAQ ва шакли дархостро месозад.\n\n**2. Қолаб.** "
                    "Сенарияи тайёрро интихоб кунед: дастгирӣ, тарабхона, мағоза, сабти қабул ва ғайра.\n\n**3. Аз сифр.** "
                    "Созандаи визуалиро кушоед ва блокҳоро худатон пайваст намоед.\n\n### Пеш аз нашр санҷед\n**Майдони "
                    "санҷиш**-ро кушоед ва бевосита дар браузер бо бот гап занед.\n\n### Матнҳоро бо як клик таҳрир кунед\n"
                    "Блокро интихоб карда **Асбобҳои AI**-ро истифода баред: *Беҳтар кардан*, *Кӯтоҳ кардан*, *Тарҷума*, *Эмодзи*."),
                "quiz": [
                    q(L("Which way is the fastest for beginners?", "Какой способ самый быстрый для новичка?",
                        "Барои навомӯз кадом роҳ тезтар аст?"),
                      [L("Magic AI builder", "AI-конструктор", "Созандаи ҷодугарии AI"),
                       L("Writing code", "Написать код", "Навиштани код"),
                       L("Hiring a developer", "Нанять программиста", "Киро кардани барномасоз")], 0),
                    q(L("Where can you test a bot before publishing?", "Где проверить бота до публикации?",
                        "Ботро пеш аз нашр дар куҷо санҷидан мумкин аст?"),
                      [L("Only in Telegram", "Только в Telegram", "Танҳо дар Telegram"),
                       L("In the Playground", "В тест-площадке", "Дар майдони санҷиш"),
                       L("Nowhere", "Нигде", "Дар ҳеҷ куҷо")], 1),
                ],
            },
            {
                "slug": "telegram-publish", "minutes": 5,
                "title": L("Connect Telegram and publish", "Подключите Telegram и опубликуйте",
                           "Telegram-ро пайваст кунед ва нашр намоед"),
                "summary": L("Token from @BotFather, publishing and versions.", "Токен от @BotFather, публикация и версии.",
                             "Токен аз @BotFather, нашр ва версияҳо."),
                "content": L(
                    "## Get a token from @BotFather\n1. Open **@BotFather** in Telegram.\n2. Send `/newbot`.\n3. Enter "
                    "a name (e.g. *Coffee Helper*) and a username ending with **bot** (e.g. *coffee_helper_bot*).\n"
                    "4. Copy the token — it looks like `123456789:AA...`.\n\n## Connect in BotDelus\nOpen your bot → "
                    "**Telegram** → paste the token → **Connect**.\n\n## Publish\nPress **Publish**. BotDelus saves a "
                    "version and the bot goes live. Made a mistake? Open **Versions** and restore the previous one.\n\n"
                    "> 🔒 Keep the token secret: whoever has it controls your bot. BotDelus stores it encrypted.",
                    "## Получите токен у @BotFather\n1. Откройте **@BotFather** в Telegram.\n2. Отправьте `/newbot`.\n"
                    "3. Введите имя (например, *Coffee Helper*) и username, оканчивающийся на **bot** (например, "
                    "*coffee_helper_bot*).\n4. Скопируйте токен — он выглядит как `123456789:AA...`.\n\n## Подключите в "
                    "BotDelus\nОткройте бота → **Telegram** → вставьте токен → **Подключить**.\n\n## Опубликуйте\n"
                    "Нажмите **Опубликовать**. BotDelus сохранит версию, и бот заработает. Ошиблись? Откройте **Версии** "
                    "и восстановите предыдущую.\n\n> 🔒 Храните токен в секрете: у кого токен, тот управляет ботом. "
                    "BotDelus хранит его в зашифрованном виде.",
                    "## Аз @BotFather токен гиред\n1. Дар Telegram **@BotFather**-ро кушоед.\n2. `/newbot`-ро фиристед.\n"
                    "3. Ном (масалан, *Coffee Helper*) ва username-и бо **bot** тамомшаванда (*coffee_helper_bot*) ворид "
                    "кунед.\n4. Токенро нусха гиред — он монанди `123456789:AA...` аст.\n\n## Дар BotDelus пайваст кунед\n"
                    "Ботро кушоед → **Telegram** → токенро гузоред → **Пайваст**.\n\n## Нашр кунед\n**Нашр**-ро пахш кунед. "
                    "BotDelus версияро захира карда ботро фаъол мекунад. Хато кардед? **Версияҳо**-ро кушоед ва қаблиро "
                    "барқарор кунед.\n\n> 🔒 Токенро махфӣ нигоҳ доред: BotDelus онро дар шакли рамзгузоришуда нигоҳ медорад."),
                "quiz": [
                    q(L("Which Telegram bot gives you a token?", "Какой бот в Telegram выдаёт токен?",
                        "Кадом боти Telegram токен медиҳад?"),
                      [L("@BotFather", "@BotFather", "@BotFather"), L("@TokenBot", "@TokenBot", "@TokenBot"), L("@Telegram", "@Telegram", "@Telegram")], 0),
                    q(L("When do builder changes go live?", "Когда изменения в конструкторе вступают в силу?",
                        "Тағйироти созанда кай фаъол мешаванд?"),
                      [L("Immediately", "Сразу", "Дарҳол"), L("After Publish", "После публикации", "Пас аз нашр"), L("Next day", "На следующий день", "Рӯзи дигар")], 1),
                ],
            },
        ],
    },
    {
        "slug": "ai-bots", "level": "intermediate", "icon": "sparkles", "color": "#d946ef", "order": 2,
        "title": L("AI-powered bots", "Боты с искусственным интеллектом", "Ботҳо бо зеҳни сунъӣ (AI)"),
        "description": L("Teach your bot your business and write great AI instructions.",
                         "Научите бота вашему бизнесу и пишите отличные инструкции для AI.",
                         "Ботро ба тиҷорататон омӯзонед ва дастурҳои беҳтарини AI нависед."),
        "lessons": [
            {
                "slug": "how-ai-replies-work", "minutes": 5,
                "title": L("How AI replies work", "Как работают AI-ответы", "Посухҳои AI чӣ гуна кор мекунанд"),
                "summary": L("AI blocks, fallback answers and BotDelus AI.", "AI-блоки, ответы на непонятное и BotDelus AI.",
                             "Блокҳои AI, посух ба саволҳои ношинос ва BotDelus AI."),
                "content": L(
                    "## Two kinds of answers\n**Scenario answers** are written by you in blocks: precise and predictable."
                    "\n**AI answers** are generated for free-form questions: flexible and human-like.\n\n## AI blocks\n"
                    "- **AI chat** — free conversation until the user types `/menu`.\n- **AI reply** — one smart message "
                    "inside a scenario (e.g. a personal recommendation).\n\n## Answers to unknown messages\nTurn on "
                    "**“AI answers unknown messages”** — if the user writes something the scenario doesn't expect, AI "
                    "replies instead of “I don't understand”.\n\n## BotDelus AI\nBy default BotDelus automatically picks "
                    "the best available AI model and switches to another one if a model is busy — you don't have to "
                    "configure anything.",
                    "## Два вида ответов\n**Ответы сценария** пишете вы в блоках: точно и предсказуемо.\n**AI-ответы** "
                    "генерируются на свободные вопросы: гибко и по-человечески.\n\n## AI-блоки\n- **AI-чат** — свободный "
                    "диалог, пока пользователь не напишет `/menu`.\n- **AI-ответ** — одно умное сообщение внутри сценария "
                    "(например, персональная рекомендация).\n\n## Ответы на непонятные сообщения\nВключите **«AI отвечает "
                    "на непонятные сообщения»** — если пользователь пишет то, чего нет в сценарии, AI ответит вместо "
                    "«Я вас не понял».\n\n## BotDelus AI\nПо умолчанию BotDelus сам выбирает лучшую доступную AI-модель и "
                    "переключается на другую, если модель занята, — ничего настраивать не нужно.",
                    "## Ду навъи посух\n**Посухҳои сенария** аз ҷониби шумо дар блокҳо навишта мешаванд: дақиқ ва пешгӯишаванда.\n"
                    "**Посухҳои AI** барои саволҳои озод тавлид мешаванд: чандир ва табиӣ.\n\n## Блокҳои AI\n- **AI-чат** — "
                    "сӯҳбати озод то вақте корбар `/menu` нанависад.\n- **AI-посух** — як паёми оқилона дар дохили сенария.\n\n"
                    "## Посух ба паёмҳои ношинос\n**«AI ба паёмҳои нофаҳмо ҷавоб медиҳад»**-ро фаъол кунед — ба ҷои "
                    "«Нафаҳмидам», AI посух медиҳад.\n\n## BotDelus AI\nBotDelus худкор беҳтарин модели AI-ро интихоб мекунад "
                    "ва агар яке банд бошад, фавран ба дигараш мегузарад."),
                "quiz": [
                    q(L("Which block keeps a free conversation with AI?", "Какой блок ведёт свободный диалог с AI?",
                        "Кадом блок бо AI сӯҳбати озод мебарад?"),
                      [L("AI chat", "AI-чат", "AI-чат"), L("Condition", "Условие", "Шарт"), L("Delay", "Пауза", "Таваққуф")], 0),
                    q(L("What happens if a model is busy?", "Что будет, если модель занята?",
                        "Агар як модел банд бошад, чӣ мешавад?"),
                      [L("The bot stops", "Бот остановится", "Бот қатъ мешавад"),
                       L("BotDelus switches to another model", "BotDelus переключится на другую модель", "BotDelus ба модели дигар мегузарад"),
                       L("You must restart the server", "Нужно перезапустить сервер", "Серверро аз нав оғоз кардан лозим")], 1),
                ],
            },
            {
                "slug": "knowledge-base", "minutes": 6,
                "title": L("Train your bot with a knowledge base", "Обучите бота базой знаний",
                           "Ботро бо пойгоҳи дониш омӯзонед"),
                "summary": L("Texts, files, web pages and FAQ.", "Тексты, файлы, страницы сайта и FAQ.",
                             "Матнҳо, файлҳо, саҳифаҳои сомона ва FAQ."),
                "content": L(
                    "## Why a knowledge base\nAI knows a lot about the world, but nothing about **your** prices, "
                    "services and rules. The knowledge base fixes that.\n\n## What you can add\n- **Text** — paste "
                    "any information.\n- **Files** — PDF, DOCX, TXT, CSV.\n- **Web pages** — BotDelus reads your site.\n"
                    "- **FAQ** — question–answer pairs. Exact matches are answered instantly without spending AI "
                    "requests.\n\n## Best practices\n1. Write facts clearly: prices, addresses, schedules.\n2. One topic "
                    "— one paragraph.\n3. Check answers in **Knowledge → Search test**.\n4. Update information when it "
                    "changes.",
                    "## Зачем база знаний\nAI много знает о мире, но ничего не знает о **ваших** ценах, услугах и "
                    "правилах. База знаний это исправляет.\n\n## Что можно добавить\n- **Текст** — вставьте любую "
                    "информацию.\n- **Файлы** — PDF, DOCX, TXT, CSV.\n- **Страницы сайта** — BotDelus прочитает ваш "
                    "сайт.\n- **FAQ** — пары вопрос-ответ. Точные совпадения отвечаются мгновенно и не тратят "
                    "AI-запросы.\n\n## Лучшие практики\n1. Пишите факты чётко: цены, адреса, расписание.\n2. Одна тема — "
                    "один абзац.\n3. Проверяйте ответы в **База знаний → Тест поиска**.\n4. Обновляйте информацию, когда "
                    "она меняется.",
                    "## Чаро пойгоҳи дониш лозим аст\nAI дар бораи ҷаҳон бисёр медонад, вале дар бораи нархҳо, хизматҳо "
                    "ва қоидаҳои **шумо** намедонад. Пойгоҳи дониш инро ҳал мекунад.\n\n## Чиро илова кардан мумкин аст\n"
                    "- **Матн** — дилхоҳ маълумот.\n- **Файлҳо** — PDF, DOCX, TXT, CSV.\n- **Саҳифаҳои сомона** — BotDelus "
                    "сомонаи шуморо мехонад.\n- **FAQ** — ҷуфтҳои саволу ҷавоб. Мувофиқати дақиқ бе сарфи дархости AI "
                    "фавран посух мегирад.\n\n## Тавсияҳо\n1. Далелҳоро равшан нависед: нарх, суроға, реҷа.\n2. Як мавзӯъ — "
                    "як банд.\n3. Посухҳоро дар **Пойгоҳи дониш → Санҷиши ҷустуҷӯ** санҷед."),
                "quiz": [
                    q(L("Which source answers instantly without AI?", "Какой источник отвечает мгновенно без AI?",
                        "Кадом манбаъ бе AI фавран посух медиҳад?"),
                      [L("FAQ", "FAQ", "FAQ"), L("PDF file", "PDF-файл", "Файли PDF"), L("Web page", "Страница сайта", "Саҳифаи сомона")], 0),
                    q(L("Why add a knowledge base?", "Зачем добавлять базу знаний?",
                        "Чаро пойгоҳи донишро илова мекунанд?"),
                      [L("To teach the bot facts about your business", "Чтобы научить бота фактам о вашем бизнесе",
                         "Барои омӯзонидани далелҳои тиҷорататон ба бот"),
                       L("To make the bot slower", "Чтобы бот работал медленнее", "Барои суст кардани бот"),
                       L("It is required by Telegram", "Этого требует Telegram", "Telegram талаб мекунад")], 0),
                ],
            },
            {
                "slug": "writing-instructions", "minutes": 6,
                "title": L("Writing great AI instructions", "Как писать отличные инструкции для AI",
                           "Чӣ гуна дастурҳои беҳтарини AI нависем"),
                "summary": L("Role, tone, rules and examples.", "Роль, тон, правила и примеры.",
                             "Нақш, оҳанг, қоидаҳо ва мисолҳо."),
                "content": L(
                    "## The formula of a good instruction\n**Role + Goal + Tone + Rules + Format.**\n\n**Example:**\n> You "
                    "are the friendly assistant of “Sweet Home” bakery. Help customers choose cakes and place orders. "
                    "Speak warmly and briefly. Never invent prices — use only the knowledge base. If you are unsure, "
                    "offer to call a manager. Answer in 2–3 sentences.\n\n## Tips\n- Be specific: “answer in 2–3 "
                    "sentences” works better than “be short”.\n- Tell the bot what **not** to do.\n- Use the **AI "
                    "Studio → Instruction generator** to get a strong first version.\n- Lower **temperature** (0.2–0.4) "
                    "for precise answers, raise it (0.7+) for creative texts.",
                    "## Формула хорошей инструкции\n**Роль + Цель + Тон + Правила + Формат.**\n\n**Пример:**\n> Ты — "
                    "дружелюбный ассистент пекарни «Sweet Home». Помогай клиентам выбрать торт и оформить заказ. Говори "
                    "тепло и кратко. Никогда не придумывай цены — используй только базу знаний. Если не уверен, предложи "
                    "связаться с менеджером. Отвечай в 2–3 предложениях.\n\n## Советы\n- Будьте конкретны: «отвечай в 2–3 "
                    "предложениях» работает лучше, чем «будь краток».\n- Укажите, чего боту делать **нельзя**.\n- "
                    "Используйте **AI Studio → Генератор инструкций**, чтобы получить сильную первую версию.\n- Уменьшите "
                    "**temperature** (0.2–0.4) для точных ответов, увеличьте (0.7+) для креативных текстов.",
                    "## Формулаи дастури хуб\n**Нақш + Ҳадаф + Оҳанг + Қоидаҳо + Шакл.**\n\n**Мисол:**\n> Ту ассистенти "
                    "меҳрубони нонвойхонаи «Sweet Home» ҳастӣ. Ба муштариён дар интихоби торт ва фармоиш кӯмак кун. Гарм "
                    "ва кӯтоҳ гап зан. Нархҳоро бофта набарор — танҳо пойгоҳи донишро истифода бар. Бо 2–3 ҷумла посух деҳ.\n\n"
                    "## Маслиҳатҳо\n- Мушаххас бошед: «дар 2–3 ҷумла посух деҳ» аз «кӯтоҳ бош» беҳтар кор мекунад.\n- "
                    "**temperature**-ро барои посухҳои дақиқ пасттар (0.2–0.4) ва барои эҷодӣ баландтар (0.7+) гузоред."),
                "quiz": [
                    q(L("Which instruction is better?", "Какая инструкция лучше?", "Кадом дастур беҳтар аст?"),
                      [L("Be nice", "Будь милым", "Меҳрубон бош"),
                       L("You are a bakery assistant; answer in 2–3 sentences; never invent prices",
                         "Ты ассистент пекарни; отвечай в 2–3 предложениях; не придумывай цены",
                         "Ту ассистенти нонвойхонаӣ; дар 2–3 ҷумла посух деҳ; нарх бофта набарор"),
                       L("Answer everything", "Отвечай на всё", "Ба ҳама чиз ҷавоб деҳ")], 1),
                    q(L("Which temperature suits precise answers?", "Какая temperature подходит для точных ответов?",
                        "Барои посухҳои дақиқ кадом temperature мувофиқ аст?"),
                      [L("0.2–0.4", "0.2–0.4", "0.2–0.4"), L("1.5", "1.5", "1.5"), L("It doesn't matter", "Неважно", "Фарқ надорад")], 0),
                ],
            },
        ],
    },
    {
        "slug": "growth", "level": "advanced", "icon": "trending-up", "color": "#10b981", "order": 3,
        "title": L("Grow your business with bots", "Развивайте бизнес с ботами", "Тиҷоратро бо ботҳо рушд диҳед"),
        "description": L("Leads, analytics, broadcasts and live chat.", "Заявки, аналитика, рассылки и живой чат.", "Дархостҳо, аналитика, паҳнкунӣ ва чати зинда."),
        "lessons": [
            {
                "slug": "collect-leads", "minutes": 5,
                "title": L("Collect leads automatically", "Автоматический сбор заявок",
                           "Ҷамъоварии худкори дархостҳо"),
                "summary": L("Questions, validation and instant alerts.", "Вопросы, проверка ввода и мгновенные уведомления.",
                             "Саволҳо, санҷиши воридкунӣ ва огоҳиномаҳои фаврӣ."),
                "content": L(
                    "## A lead form in 3 blocks\n1. **Question** “What's your name?” → variable `name`.\n2. **Question** "
                    "with type **Phone** → variable `phone` (BotDelus checks the format).\n3. **Save lead** — saves the "
                    "answers and notifies your team by e-mail.\n\n## Increase conversion\n- Offer a reason: discount, "
                    "free consultation, gift.\n- Ask only what you really need.\n- Thank the user by name: "
                    "`Thank you, {{name}}!`\n\n## Work with leads\nOpen **Leads**: change statuses (new → in progress → "
                    "won), add notes and export to CSV.",
                    "## Форма заявки из 3 блоков\n1. **Вопрос** «Как вас зовут?» → переменная `name`.\n2. **Вопрос** с "
                    "типом **Телефон** → переменная `phone` (BotDelus проверит формат).\n3. **Сохранить заявку** — "
                    "сохраняет ответы и уведомляет команду по e-mail.\n\n## Повышайте конверсию\n- Дайте повод: скидка, "
                    "бесплатная консультация, подарок.\n- Спрашивайте только то, что действительно нужно.\n- Благодарите "
                    "по имени: `Спасибо, {{name}}!`\n\n## Работа с заявками\nОткройте **Заявки**: меняйте статусы (новая "
                    "→ в работе → успешна), добавляйте заметки и выгружайте в CSV.",
                    "## Шакли дархост аз 3 блок\n1. **Савол** «Номи шумо чист?» → тағйирёбандаи `name`.\n2. **Савол** бо "
                    "навъи **Телефон** → тағйирёбандаи `phone` (BotDelus форматро месанҷад).\n3. **Захираи дархост** — "
                    "ҷавобҳоро захира карда ба даста тавассути e-mail хабар медиҳад.\n\n## Баланд бардоштани конверсия\n"
                    "- Сабаб пешниҳод кунед: тахфиф, машварати ройгон, тӯҳфа.\n- Танҳо маълумоти заруриро пурсед.\n"
                    "- Бо ном ташаккур гӯед: `Ташаккур, {{name}}!`\n\n## Кор бо дархостҳо\n**Дархостҳо**-ро кушоед ва "
                    "ба CSV содир кунед."),
                "quiz": [
                    q(L("Which block saves answers as a lead?", "Какой блок сохраняет ответы как заявку?",
                        "Кадом блок ҷавобҳоро ҳамчун дархост захира мекунад?"),
                      [L("Save lead", "Сохранить заявку", "Захираи дархост"),
                       L("Message", "Сообщение", "Паём"), L("Delay", "Пауза", "Таваққуф")], 0),
                    q(L("How to increase conversion?", "Как повысить конверсию?",
                        "Конверсияро чӣ гуна баланд бардоштан мумкин?"),
                      [L("Ask 20 questions", "Задать 20 вопросов", "20 савол додан"),
                       L("Offer a bonus for contacts", "Предложить бонус за контакты", "Барои тамос бонус пешниҳод кардан"),
                       L("Hide the form", "Спрятать форму", "Шаклро пинҳон кардан")], 1),
                ],
            },
            {
                "slug": "analytics-reports", "minutes": 5,
                "title": L("Analytics and AI reports", "Аналитика и AI-отчёты", "Аналитика ва ҳисоботи AI"),
                "summary": L("Metrics that matter and AI recommendations.", "Важные метрики и AI-рекомендации.",
                             "Нишондиҳандаҳои муҳим ва тавсияҳои AI."),
                "content": L(
                    "## Key metrics\n- **Messages** and **new contacts** — how popular the bot is.\n- **Lead "
                    "conversion** — how many conversations end with a request.\n- **Unanswered rate** — how often the "
                    "bot didn't understand the user.\n- **Top questions** — what people really ask.\n\n## AI report\n"
                    "Press **AI report** in Analytics: BotDelus AI studies your statistics and gives a health score, "
                    "problems and concrete recommendations.\n\n## Weekly routine (10 minutes)\n1. Check top questions → "
                    "add missing answers to FAQ.\n2. Look at the unanswered rate → improve the scenario.\n3. Compare "
                    "with last week.",
                    "## Ключевые метрики\n- **Сообщения** и **новые контакты** — насколько популярен бот.\n- **Конверсия "
                    "в заявки** — сколько диалогов заканчивается заявкой.\n- **Доля непонятых** — как часто бот не понял "
                    "пользователя.\n- **Популярные вопросы** — что люди спрашивают на самом деле.\n\n## AI-отчёт\nНажмите "
                    "**AI-отчёт** в аналитике: BotDelus AI изучит статистику и выдаст оценку, проблемы и конкретные "
                    "рекомендации.\n\n## Еженедельная рутина (10 минут)\n1. Посмотрите популярные вопросы → добавьте "
                    "недостающие ответы в FAQ.\n2. Проверьте долю непонятых → улучшите сценарий.\n3. Сравните с прошлой "
                    "неделей.",
                    "## Нишондиҳандаҳои асосӣ\n- **Паёмҳо** ва **тамосҳои нав** — маъруфияти бот.\n- **Конверсия ба "
                    "дархост** — чанд фоизи сӯҳбатҳо бо дархост анҷом меёбанд.\n- **Саволҳои маъмул** — одамон бештар чӣ "
                    "мепурсанд.\n\n## Ҳисоботи AI\nДар Аналитика **Ҳисоботи AI**-ро пахш кунед: BotDelus AI омори шуморо "
                    "омӯхта баҳо, мушкилот ва тавсияҳои мушаххас медиҳад."),
                "quiz": [
                    q(L("What does 'lead conversion' show?", "Что показывает «конверсия в заявки»?",
                        "«Конверсия ба дархост» чиро нишон медиҳад?"),
                      [L("Share of conversations that end with a request", "Долю диалогов, закончившихся заявкой",
                         "Ҳиссаи сӯҳбатҳое, ки бо дархост анҷом меёбанд"),
                       L("Server speed", "Скорость сервера", "Суръати сервер"),
                       L("Number of bots", "Количество ботов", "Шумораи ботҳо")], 0),
                    q(L("What to do with top questions?", "Что делать с популярными вопросами?",
                        "Бо саволҳои маъмул чӣ кор кардан лозим?"),
                      [L("Add them to FAQ", "Добавить в FAQ", "Ба FAQ илова кардан"),
                       L("Delete them", "Удалить", "Нест кардан"),
                       L("Nothing", "Ничего", "Ҳеҷ чиз")], 0),
                ],
            },
            {
                "slug": "broadcasts-live-chat", "minutes": 5,
                "title": L("Broadcasts and live chat", "Рассылки и живой чат", "Паҳнкунӣ ва чати зинда"),
                "summary": L("Talk to all subscribers and step into any chat.", "Пишите всем подписчикам и подключайтесь к любому чату.",
                             "Ба ҳамаи обуначиён нависед ва ба дилхоҳ чат ворид шавед."),
                "content": L(
                    "## Broadcasts\nSend news, promotions or reminders to everyone who started your Telegram bot: "
                    "**Bot → Broadcasts → New**. Add an image and link buttons. Tips: don't send more than 2–3 per "
                    "week and always give value.\n\n## Live chat (Inbox)\nThe **Handoff** block pauses the bot and calls "
                    "your team. Open **Inbox**, reply as an operator and press **Resolve** to give the chat back to the "
                    "bot. You can also **Take over** any conversation manually.",
                    "## Рассылки\nОтправляйте новости, акции или напоминания всем, кто запустил вашего Telegram-бота: "
                    "**Бот → Рассылки → Новая**. Добавьте картинку и кнопки-ссылки. Советы: не чаще 2–3 раз в неделю и "
                    "всегда с пользой.\n\n## Живой чат (Входящие)\nБлок **Передать оператору** ставит бота на паузу и зовёт "
                    "команду. Откройте **Входящие**, ответьте как оператор и нажмите **Завершить**, чтобы вернуть чат "
                    "боту. Также можно **Перехватить** любой диалог вручную.",
                    "## Паҳнкунӣ\nБа ҳамаи обуначиёни Telegram-бот ахбор, аксия ё ёдраскунӣ фиристед: **Бот → Паҳнкунӣ "
                    "→ Нав**. Расму тугма-пайванд илова кунед. Маслиҳат: дар як ҳафта аз 2–3 бор зиёд нафиристед.\n\n"
                    "## Чати зинда (Воридот)\nБлоки **Супоридан ба оператор** ботро муваққатан боздошта дастаро даъват "
                    "мекунад. Бахши **Воридот**-ро кушоед, чун оператор посух диҳед ва барои баргардонидани чат ба бот "
                    "**Анҷом додан**-ро пахш кунед."),
                "quiz": [
                    q(L("How often should you send broadcasts?", "Как часто стоит делать рассылки?",
                        "Паҳнкуниро чанд вақт як бор фиристодан беҳтар аст?"),
                      [L("Every hour", "Каждый час", "Ҳар соат"),
                       L("2–3 times a week with value", "2–3 раза в неделю и с пользой", "2–3 бор дар ҳафта ва бо фоида"),
                       L("Never", "Никогда", "Ҳеҷ гоҳ")], 1),
                    q(L("Which block calls a human operator?", "Какой блок зовёт оператора?",
                        "Кадом блок операторро даъват мекунад?"),
                      [L("Handoff to operator", "Передать оператору", "Супоридан ба оператор"),
                       L("Condition", "Условие", "Шарт"), L("End", "Конец", "Анҷом")], 0),
                ],
            },
        ],
    },
]


def seed_academy():
    from .models import Course, Lesson

    Course.objects.filter(slug="botgrid-basics").update(slug="botdelus-basics")
    for course_data in COURSES:
        course, _ = Course.objects.update_or_create(
            slug=course_data["slug"],
            defaults={k: course_data[k] for k in ("title", "description", "level", "icon", "color", "order")},
        )
        for order, lesson in enumerate(course_data["lessons"], 1):
            Lesson.objects.update_or_create(
                course=course, slug=lesson["slug"],
                defaults={"title": lesson["title"], "summary": lesson["summary"], "content": lesson["content"],
                          "order": order, "duration_minutes": lesson["minutes"], "quiz": lesson["quiz"]},
            )
