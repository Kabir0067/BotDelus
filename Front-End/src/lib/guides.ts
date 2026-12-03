// Step-by-step guides shown next to every setting that needs something from an external service.
import type { Lang } from "./store";

export interface GuideStep { text: string; link?: { label: string; url: string } }
export interface Guide { title: string; minutes: number; category: string; steps: GuideStep[]; tips?: string[]; warning?: string }

type Bi = { ru: Guide; en: Guide; tg?: Guide };

const G: Record<string, Bi> = {
  telegram_token: {
    ru: { title: "Как получить токен Telegram-бота", minutes: 2, category: "Telegram", steps: [
      { text: "Откройте в Telegram официального бота @BotFather (с синей галочкой).", link: { label: "Открыть @BotFather", url: "https://t.me/BotFather" } },
      { text: "Отправьте команду /newbot." },
      { text: "Придумайте имя бота — так его увидят клиенты (например: «Кофейня Арома»)." },
      { text: "Придумайте username латиницей, оканчивающийся на bot (например: aroma_coffee_bot)." },
      { text: "BotFather пришлёт токен вида 123456789:AAH… — скопируйте его целиком и вставьте в BotDelus." },
    ], tips: ["Аватар и описание можно поменять там же: /mybots → ваш бот → Edit Bot.", "Токен — это пароль бота. Никому его не отправляйте."],
    warning: "Если токен «утёк», в @BotFather выберите /revoke — старый перестанет работать." },
    en: { title: "How to get a Telegram bot token", minutes: 2, category: "Telegram", steps: [
      { text: "Open the official @BotFather bot (blue check mark) in Telegram.", link: { label: "Open @BotFather", url: "https://t.me/BotFather" } },
      { text: "Send the /newbot command." },
      { text: "Choose a display name — customers will see it (e.g. “Aroma Coffee”)." },
      { text: "Choose a latin username ending in bot (e.g. aroma_coffee_bot)." },
      { text: "BotFather replies with a token like 123456789:AAH… — copy it completely and paste it into BotDelus." },
    ], tips: ["Change the avatar and description there too: /mybots → your bot → Edit Bot.", "The token is the bot's password. Never share it."],
    warning: "If the token leaks, use /revoke in @BotFather — the old one stops working." },
    tg: { title: "Чӣ тавр токени Telegram-ботро гирифтан мумкин аст", minutes: 2, category: "Telegram", steps: [
      { text: "Дар Telegram боти расмии @BotFather-ро (бо аломати кабуд) кушоед.", link: { label: "Кушодани @BotFather", url: "https://t.me/BotFather" } },
      { text: "Фармони /newbot-ро фиристед." },
      { text: "Барои бот ном интихоб кунед — муштариён онро мебинанд (масалан: «Қаҳвахонаи Арома»)." },
      { text: "Username-ро бо ҳарфҳои лотинӣ нависед, ки бо bot тамом шавад (масалан: aroma_coffee_bot)." },
      { text: "BotFather токени монанди 123456789:AAH… мефиристад — онро пурра нусхабардорӣ карда ба BotDelus гузоред." },
    ], tips: ["Аватар ва тавсифро низ ҳамон ҷо иваз кардан мумкин аст: /mybots → боти шумо → Edit Bot.", "Токен — рамзи бот аст. Онро ба касе нафиристед."],
    warning: "Агар токен фош шавад, дар @BotFather /revoke-ро пахш кунед — токени кӯҳна қатъ мешавад." },
  },
  telegram_payments: {
    ru: { title: "Оплата картой в Telegram", minutes: 5, category: "Telegram", steps: [
      { text: "Telegram Stars ⭐ работают сразу — ничего подключать не нужно (валюта XTR в блоке «Оплата»)." },
      { text: "Для карт: @BotFather → /mybots → ваш бот → Payments.", link: { label: "Открыть @BotFather", url: "https://t.me/BotFather" } },
      { text: "Выберите платёжного провайдера, доступного в вашей стране, и пройдите его подключение." },
      { text: "Скопируйте выданный токен провайдера (… :LIVE:… или … :TEST:…) и вставьте в поле «Токен провайдера»." },
    ], tips: ["Сначала проверьте всё с TEST-токеном — деньги не списываются."] },
    en: { title: "Card payments in Telegram", minutes: 5, category: "Telegram", steps: [
      { text: "Telegram Stars ⭐ work right away — nothing to connect (currency XTR in the Payment block)." },
      { text: "For cards: @BotFather → /mybots → your bot → Payments.", link: { label: "Open @BotFather", url: "https://t.me/BotFather" } },
      { text: "Pick a payment provider available in your country and complete its setup." },
      { text: "Copy the provider token (…:LIVE:… or …:TEST:…) and paste it into “Provider token”." },
    ], tips: ["Test everything with a TEST token first — no money is charged."] },
    tg: { title: "Пардохт бо корт дар Telegram", minutes: 5, category: "Telegram", steps: [
      { text: "Telegram Stars ⭐ фавран кор мекунанд — пайвасткунии иловагӣ лозим нест (асъори XTR дар блоки «Пардохт»)." },
      { text: "Барои кортҳо: @BotFather → /mybots → боти шумо → Payments.", link: { label: "Кушодани @BotFather", url: "https://t.me/BotFather" } },
      { text: "Провайдери пардохти дастрасро дар кишвари худ интихоб ва пайваст намоед." },
      { text: "Токени провайдерро (…:LIVE:… ё …:TEST:…) нусхабардорӣ карда ба майдони «Токени провайдер» гузоред." },
    ], tips: ["Аввал бо токени TEST санҷед — маблағ ситонида намешавад."] },
  },
  telegram_groups: {
    ru: { title: "Бот в группе Telegram", minutes: 2, category: "Telegram", steps: [
      { text: "Добавьте бота в группу: профиль группы → Добавить участника → найдите вашего бота." },
      { text: "Выберите режим: «упоминания и команды» — бот отвечает на @имя, ответы и /команды." },
      { text: "Для режима «все сообщения» отключите приватность: @BotFather → /setprivacy → ваш бот → Disable.", link: { label: "Открыть @BotFather", url: "https://t.me/BotFather" } },
    ], tips: ["Сделайте бота администратором, если он должен удалять сообщения или видеть всё."] },
    en: { title: "Bot in a Telegram group", minutes: 2, category: "Telegram", steps: [
      { text: "Add the bot to a group: group profile → Add members → find your bot." },
      { text: "Pick a mode: “mentions and commands” — the bot answers @name, replies and /commands." },
      { text: "For “every message” disable privacy: @BotFather → /setprivacy → your bot → Disable.", link: { label: "Open @BotFather", url: "https://t.me/BotFather" } },
    ], tips: ["Make the bot an admin if it must see everything."] },
    tg: { title: "Бот дар гурӯҳи Telegram", minutes: 2, category: "Telegram", steps: [
      { text: "Ботро ба гурӯҳ илова кунед: профили гурӯҳ → Илова кардани иштирокчӣ → боти худро ёбед." },
      { text: "Реҷаро интихоб кунед: «зикрҳо ва фармонҳо» — бот ба @ном, посухҳо ва /фармонҳо ҷавоб медиҳад." },
      { text: "Барои реҷаи «ҳамаи паёмҳо» махфиятро хомӯш кунед: @BotFather → /setprivacy → боти шумо → Disable.", link: { label: "Кушодани @BotFather", url: "https://t.me/BotFather" } },
    ], tips: ["Агар бот бояд ҳамаи паёмҳоро бинад ё тоза кунад, ӯро админ таъин кунед."] },
  },
  telegram_commands: {
    ru: { title: "Меню команд и описание бота", minutes: 1, category: "Telegram", steps: [
      { text: "Команды появятся в кнопке «Меню» слева от поля ввода — клиенту не нужно ничего печатать." },
      { text: "Имя команды — латиница, цифры и _ (например: price, help). Описание — коротко, что она делает." },
      { text: "Чтобы команда что-то делала, добавьте в конструкторе блок «Команда» с тем же именем и соедините его со следующими блоками." },
      { text: "Описание видно новым пользователям до нажатия «Start», короткое описание — в профиле бота." },
    ] },
    en: { title: "Command menu and bot description", minutes: 1, category: "Telegram", steps: [
      { text: "Commands appear under the “Menu” button next to the input — customers don't need to type anything." },
      { text: "Command names: latin letters, digits and _ (e.g. price, help). Description: what it does, briefly." },
      { text: "To make a command do something, add a “Command” block with the same name in the builder and connect it." },
      { text: "The description is shown to new users before they press “Start”; the short one — on the bot profile." },
    ] },
    tg: { title: "Менюи фармонҳо ва тавсифи бот", minutes: 1, category: "Telegram", steps: [
      { text: "Фармонҳо дар тугмаи «Меню» дар паҳлӯи майдони воридкунӣ пайдо мешаванд — муштарӣ чизеро чоп намекунад." },
      { text: "Номи фармон: ҳарфҳои лотинӣ, рақамҳо ва _ (масалан: price, help). Тавсиф: кӯтоҳ чӣ кор мекунад." },
      { text: "Барои кор кардани фармон, дар созанда блоки «Фармон»-ро бо ҳамон ном гузоред ва ба блокҳои дигар пайваст кунед." },
      { text: "Тавсиф пеш аз пахши «Start» ба корбарони нав намоиш дода мешавад; тавсифи кӯтоҳ дар профили бот." },
    ] },
  },
  whatsapp: {
    ru: { title: "Подключение WhatsApp Business (Cloud API)", minutes: 15, category: "Meta", steps: [
      { text: "Создайте приложение на Meta for Developers → My Apps → Create App → тип «Business».", link: { label: "developers.facebook.com", url: "https://developers.facebook.com/apps" } },
      { text: "В приложении добавьте продукт WhatsApp → API Setup. Добавьте и подтвердите свой номер телефона." },
      { text: "Скопируйте Phone number ID (на странице API Setup)." },
      { text: "Постоянный токен: Business Settings → Users → System users → Add → назначьте приложение и права whatsapp_business_messaging и whatsapp_business_management → Generate token.", link: { label: "Business Settings", url: "https://business.facebook.com/settings/system-users" } },
      { text: "App Secret: в приложении Settings → Basic → App secret → Show." },
      { text: "Вставьте Phone number ID, токен и App Secret в BotDelus и нажмите «Подключить»." },
      { text: "В Meta: WhatsApp → Configuration → Webhook → Edit: вставьте Webhook URL и Verify token из BotDelus → Verify and save → подпишитесь на поле messages." },
    ], tips: ["Временный токен из API Setup живёт 24 часа — для работы нужен постоянный (System user)."],
    warning: "Бот может писать первым только по шаблонам Meta; отвечать клиенту можно свободно 24 часа после его сообщения." },
    en: { title: "Connect WhatsApp Business (Cloud API)", minutes: 15, category: "Meta", steps: [
      { text: "Create an app at Meta for Developers → My Apps → Create App → type “Business”.", link: { label: "developers.facebook.com", url: "https://developers.facebook.com/apps" } },
      { text: "Add the WhatsApp product → API Setup. Add and verify your phone number." },
      { text: "Copy the Phone number ID (on the API Setup page)." },
      { text: "Permanent token: Business Settings → Users → System users → Add → assign the app with whatsapp_business_messaging and whatsapp_business_management → Generate token.", link: { label: "Business Settings", url: "https://business.facebook.com/settings/system-users" } },
      { text: "App Secret: app Settings → Basic → App secret → Show." },
      { text: "Paste the Phone number ID, token and App Secret into BotDelus and press “Connect”." },
      { text: "In Meta: WhatsApp → Configuration → Webhook → Edit: paste BotDelus's Webhook URL and Verify token → Verify and save → subscribe to messages." },
    ], tips: ["The temporary token from API Setup lasts 24 hours — use a permanent System user token."],
    warning: "Bots may start a chat only with Meta templates; replies are free within 24 hours of the customer's message." },
    tg: { title: "Пайвасти WhatsApp Business (Cloud API)", minutes: 15, category: "Meta", steps: [
      { text: "Дар Meta for Developers барнома созед: My Apps → Create App → навъи «Business».", link: { label: "developers.facebook.com", url: "https://developers.facebook.com/apps" } },
      { text: "Маҳсулоти WhatsApp → API Setup-ро илова кунед. Рақами телефони худро илова ва тасдиқ кунед." },
      { text: "Phone number ID-ро (дар саҳифаи API Setup) нусхабардорӣ намоед." },
      { text: "Токени доимӣ: Business Settings → Users → System users → Add → барномаро бо ҳуқуқҳои whatsapp_business_messaging ва whatsapp_business_management таъин кунед → Generate token.", link: { label: "Business Settings", url: "https://business.facebook.com/settings/system-users" } },
      { text: "App Secret: дар барнома Settings → Basic → App secret → Show." },
      { text: "Phone number ID, токен ва App Secret-ро ба BotDelus гузоред ва «Пайваст»-ро пахш кунед." },
      { text: "Дар Meta: WhatsApp → Configuration → Webhook → Edit: Webhook URL ва Verify token-ро аз BotDelus гузоред → Verify and save → ба майдони messages обуна шавед." },
    ], tips: ["Токени муваққатии API Setup 24 соат кор мекунад — токени доимии System user гиред."],
    warning: "Бот метавонад аввал танҳо бо қолабҳои Meta нависад; посух ба муштарӣ дар давоми 24 соат озод аст." },
  },
  instagram: {
    ru: { title: "Подключение Instagram Direct", minutes: 12, category: "Meta", steps: [
      { text: "Переведите Instagram в профессиональный аккаунт (Бизнес или Автор): Настройки → Тип аккаунта." },
      { text: "Разрешите доступ к сообщениям: Instagram → Настройки → Сообщения → Подключённые инструменты → включить." },
      { text: "На Meta for Developers создайте приложение «Business» и добавьте продукт «Instagram» (API with Instagram Login).", link: { label: "developers.facebook.com", url: "https://developers.facebook.com/apps" } },
      { text: "В разделе API setup нажмите Generate token для вашего аккаунта и скопируйте токен." },
      { text: "App Secret: Settings → Basic → App secret." },
      { text: "Вставьте токен и App Secret в BotDelus → «Подключить»." },
      { text: "В Meta: Instagram → Webhooks → вставьте Webhook URL и Verify token из BotDelus → подпишитесь на messages." },
    ] },
    en: { title: "Connect Instagram Direct", minutes: 12, category: "Meta", steps: [
      { text: "Switch Instagram to a professional account (Business or Creator): Settings → Account type." },
      { text: "Allow message access: Instagram → Settings → Messages → Connected tools → on." },
      { text: "At Meta for Developers create a “Business” app and add the Instagram product (API with Instagram Login).", link: { label: "developers.facebook.com", url: "https://developers.facebook.com/apps" } },
      { text: "In API setup press Generate token for your account and copy it." },
      { text: "App Secret: Settings → Basic → App secret." },
      { text: "Paste the token and App Secret into BotDelus → “Connect”." },
      { text: "In Meta: Instagram → Webhooks → paste BotDelus's Webhook URL and Verify token → subscribe to messages." },
    ] },
    tg: { title: "Пайвасти Instagram Direct", minutes: 12, category: "Meta", steps: [
      { text: "Instagram-ро ба ҳисоби касбӣ (Business ё Creator) гузаронед: Settings → Account type." },
      { text: "Дастрасӣ ба паёмҳоро иҷозат диҳед: Instagram → Настройки → Паёмҳо → Асбобҳои пайваст → фаъол." },
      { text: "Дар Meta for Developers барномаи «Business» созед ва маҳсулоти «Instagram»-ро (API with Instagram Login) илова кунед.", link: { label: "developers.facebook.com", url: "https://developers.facebook.com/apps" } },
      { text: "Дар API setup барои ҳисоби худ Generate token-ро пахш кунед ва нусха гиред." },
      { text: "App Secret: Settings → Basic → App secret." },
      { text: "Токен ва App Secret-ро ба BotDelus гузоред → «Пайваст»." },
      { text: "Дар Meta: Instagram → Webhooks → Webhook URL ва Verify token-ро аз BotDelus гузоред → ба messages обуна шавед." },
    ] },
  },
  web_widget: {
    ru: { title: "Чат на сайте", minutes: 2, category: "Сайт", steps: [
      { text: "Включите виджет и выберите цвет и заголовок." },
      { text: "Скопируйте код и вставьте его перед </body> на всех страницах сайта." },
      { text: "Tilda: Настройки сайта → Ещё → HTML-код для вставки внутрь body. WordPress: плагин «Insert Headers and Footers» → Footer." },
      { text: "Опубликуйте бота — кнопка чата появится в правом нижнем углу." },
    ] },
    en: { title: "Website chat", minutes: 2, category: "Website", steps: [
      { text: "Enable the widget and choose a color and a title." },
      { text: "Copy the code and paste it before </body> on every page." },
      { text: "Tilda: Site settings → More → HTML code inside body. WordPress: “Insert Headers and Footers” plugin → Footer." },
      { text: "Publish the bot — the chat bubble appears in the bottom-right corner." },
    ] },
    tg: { title: "Чат дар сомона", minutes: 2, category: "Сомона", steps: [
      { text: "Виджетро фаъол созед ва ранг ва сарлавҳаро интихоб намоед." },
      { text: "Кодро нусха гиред ва онро пеш аз </body> дар ҳамаи саҳифаҳои сомона гузоред." },
      { text: "Tilda: Танзимоти сайт → Боз → HTML-код барои даруни body. WordPress: плагини «Insert Headers and Footers» → Footer." },
      { text: "Ботро нашр кунед — тугмаи чат дар кунҷи поёнии рост пайдо мешавад." },
    ] },
  },
  google_sheets: {
    ru: { title: "Заявки в Google Таблицу", minutes: 8, category: "CRM", steps: [
      { text: "Откройте Google Cloud Console и создайте проект.", link: { label: "console.cloud.google.com", url: "https://console.cloud.google.com/" } },
      { text: "APIs & Services → Library → включите Google Sheets API." },
      { text: "IAM & Admin → Service Accounts → Create → затем Keys → Add key → JSON — файл скачается." },
      { text: "Откройте свою таблицу → «Поделиться» → добавьте e-mail сервисного аккаунта (…@…iam.gserviceaccount.com) с правами «Редактор»." },
      { text: "ID таблицы — часть ссылки между /d/ и /edit. Вставьте ID и содержимое JSON-файла в BotDelus." },
    ] },
    en: { title: "Leads to a Google Sheet", minutes: 8, category: "CRM", steps: [
      { text: "Open Google Cloud Console and create a project.", link: { label: "console.cloud.google.com", url: "https://console.cloud.google.com/" } },
      { text: "APIs & Services → Library → enable Google Sheets API." },
      { text: "IAM & Admin → Service Accounts → Create → then Keys → Add key → JSON — a file downloads." },
      { text: "Open your sheet → Share → add the service account e-mail (…@…iam.gserviceaccount.com) as Editor." },
      { text: "The sheet ID is the part of the link between /d/ and /edit. Paste the ID and the JSON file contents into BotDelus." },
    ] },
    tg: { title: "Дархостҳо ба Google Sheets", minutes: 8, category: "CRM", steps: [
      { text: "Google Cloud Console-ро кушоед ва лоиҳа созед.", link: { label: "console.cloud.google.com", url: "https://console.cloud.google.com/" } },
      { text: "APIs & Services → Library → Google Sheets API-ро фаъол кунед." },
      { text: "IAM & Admin → Service Accounts → Create → сипас Keys → Add key → JSON — файл боргирӣ мешавад." },
      { text: "Ҷадвали худро кушоед → «Share / Мубодила» → почтаи service account (…@…iam.gserviceaccount.com)-ро бо ҳуқуқи «Editor» илова кунед." },
      { text: "ID-и ҷадвал — қисми пайванд байни /d/ ва /edit аст. ID ва мундариҷаи файли JSON-ро ба BotDelus гузоред." },
    ] },
  },
  bitrix24: {
    ru: { title: "Bitrix24", minutes: 3, category: "CRM", steps: [
      { text: "В Bitrix24: Разработчикам (или Приложения → Вебхуки) → Другое → Входящий вебхук." },
      { text: "Отметьте права: CRM (crm). Сохраните." },
      { text: "Скопируйте «Вебхук для вызова rest api» (https://ваш-портал.bitrix24.ru/rest/1/…/) и вставьте в BotDelus." },
    ] },
    en: { title: "Bitrix24", minutes: 3, category: "CRM", steps: [
      { text: "In Bitrix24: Developer resources (or Applications → Webhooks) → Other → Inbound webhook." },
      { text: "Tick the CRM (crm) permission and save." },
      { text: "Copy the “Webhook to call REST API” URL (https://your-portal.bitrix24.com/rest/1/…/) and paste it into BotDelus." },
    ] },
    tg: { title: "Bitrix24", minutes: 3, category: "CRM", steps: [
      { text: "Дар Bitrix24: Барои таҳиягарон (ё Барномаҳо → Вебхукҳо) → Дигар → Вебхуки воридотӣ." },
      { text: "Ҳуқуқҳоро қайд кунед: CRM (crm). Захира кунед." },
      { text: "«Вебхук барои даъвати REST API»-ро (https://portal.bitrix24.ru/rest/1/…/) нусха гиред ва ба BotDelus гузоред." },
    ] },
  },
  amocrm: {
    ru: { title: "amoCRM / Kommo", minutes: 5, category: "CRM", steps: [
      { text: "amoCRM → Настройки → Интеграции → «Создать интеграцию» → Внешняя интеграция." },
      { text: "Отметьте доступ к данным аккаунта, сохраните." },
      { text: "Откройте интеграцию → «Ключи и доступы» → «Сгенерировать долгосрочный токен» → скопируйте." },
      { text: "Поддомен — первая часть адреса (ваша-компания.amocrm.ru → ваша-компания). Вставьте токен и поддомен в BotDelus." },
    ] },
    en: { title: "amoCRM / Kommo", minutes: 5, category: "CRM", steps: [
      { text: "amoCRM → Settings → Integrations → Create integration → External integration." },
      { text: "Allow access to account data and save." },
      { text: "Open the integration → Keys and scopes → Generate long-lived token → copy it." },
      { text: "Subdomain is the first part of the address (yourcompany.kommo.com → yourcompany). Paste the token and subdomain into BotDelus." },
    ] },
    tg: { title: "amoCRM / Kommo", minutes: 5, category: "CRM", steps: [
      { text: "amoCRM → Танзимот → Интегратсияҳо → «Сохтани интегратсия» → Интегратсияи беруна." },
      { text: "Дастрасӣ ба маълумоти ҳисобро иҷозат диҳед ва захира кунед." },
      { text: "Интегратсияро кушоед → «Калидҳо ва дастрасӣ» → «Сохтани токени дарозмуддат» → нусха гиред." },
      { text: "Зердомен — қисми аввали суроға (shirkat.amocrm.ru → shirkat). Токен ва зердоменро ба BotDelus гузоред." },
    ] },
  },
  webhook: {
    ru: { title: "Webhook (Zapier, Make, n8n, своя CRM)", minutes: 3, category: "CRM", steps: [
      { text: "Создайте в своём сервисе «Webhook»-триггер и скопируйте его URL." },
      { text: "Вставьте URL в BotDelus и выберите события (новая заявка, оплата…)." },
      { text: "Нажмите «Отправить тест» — в сервисе появится пример данных для настройки." },
      { text: "Для безопасности проверяйте заголовок X-BotDelus-Signature: sha256=HMAC(секрет, тело)." },
    ] },
    en: { title: "Webhook (Zapier, Make, n8n, your CRM)", minutes: 3, category: "CRM", steps: [
      { text: "Create a “Webhook” trigger in your service and copy its URL." },
      { text: "Paste the URL into BotDelus and choose events (new lead, payment…)." },
      { text: "Press “Send test” — your service receives sample data to map." },
      { text: "For security, verify the X-BotDelus-Signature header: sha256=HMAC(secret, body)." },
    ] },
    tg: { title: "Webhook (Zapier, Make, n8n, CRM-и худ)", minutes: 3, category: "CRM", steps: [
      { text: "Дар хизмати худ триггери «Webhook» созед ва URL-и онро нусха гиред." },
      { text: "URL-ро ба BotDelus гузоред ва рӯйдодҳоро (дархости нав, пардохт…) интихоб кунед." },
      { text: "«Фиристодани тест»-ро пахш кунед — дар хизмати шумо намунаи додаҳо пайдо мешавад." },
      { text: "Барои амният сарлавҳаи X-BotDelus-Signature-ро санҷед: sha256=HMAC(secret, body)." },
    ] },
  },
  ai_keys: {
    ru: { title: "Бесплатные AI-ключи для сервера", minutes: 5, category: "AI", steps: [
      { text: "Google Gemini: войдите в Google AI Studio → Get API key → Create API key.", link: { label: "aistudio.google.com/apikey", url: "https://aistudio.google.com/apikey" } },
      { text: "Groq: console.groq.com → API Keys → Create API Key.", link: { label: "console.groq.com/keys", url: "https://console.groq.com/keys" } },
      { text: "OpenRouter: openrouter.ai → Keys → Create Key.", link: { label: "openrouter.ai/keys", url: "https://openrouter.ai/keys" } },
      { text: "Вставьте ключи в Back-End/.env сразу после знака «=»: GEMINI_API_KEY=…, GROQ_API_KEYS=…, OPENROUTER_API_KEYS=…" },
      { text: "Перезапустите сервер — .env читается только при запуске." },
    ], tips: ["Можно указать несколько ключей через запятую — BotDelus чередует их и обходит лимиты.", "Когда лимит модели заканчивается, BotDelus сам переходит на следующую сильную модель."] },
    en: { title: "Free AI keys for the server", minutes: 5, category: "AI", steps: [
      { text: "Google Gemini: sign in to Google AI Studio → Get API key → Create API key.", link: { label: "aistudio.google.com/apikey", url: "https://aistudio.google.com/apikey" } },
      { text: "Groq: console.groq.com → API Keys → Create API Key.", link: { label: "console.groq.com/keys", url: "https://console.groq.com/keys" } },
      { text: "OpenRouter: openrouter.ai → Keys → Create Key.", link: { label: "openrouter.ai/keys", url: "https://openrouter.ai/keys" } },
      { text: "Paste the keys into Back-End/.env right after “=”: GEMINI_API_KEY=…, GROQ_API_KEYS=…, OPENROUTER_API_KEYS=…" },
      { text: "Restart the server — .env is read only at start-up." },
    ], tips: ["Several keys separated by commas are rotated to avoid limits.", "When a model hits its limit, BotDelus switches to the next strong model automatically."] },
    tg: { title: "Калидҳои ройгони AI барои сервер", minutes: 5, category: "AI", steps: [
      { text: "Google Gemini: ба Google AI Studio ворид шавед → Get API key → Create API key.", link: { label: "aistudio.google.com/apikey", url: "https://aistudio.google.com/apikey" } },
      { text: "Groq: console.groq.com → API Keys → Create API Key.", link: { label: "console.groq.com/keys", url: "https://console.groq.com/keys" } },
      { text: "OpenRouter: openrouter.ai → Keys → Create Key.", link: { label: "openrouter.ai/keys", url: "https://openrouter.ai/keys" } },
      { text: "Калидҳоро ба Back-End/.env пас аз аломати «=» гузоред: GEMINI_API_KEY=…, GROQ_API_KEYS=…, OPENROUTER_API_KEYS=…" },
      { text: "Серверро аз нав оғоз кунед — .env танҳо ҳангоми оғоз хонда мешавад." },
    ], tips: ["Чанд калидро бо вергул ҷудо кардан мумкин — BotDelus онҳоро бо навбат истифода мебарад.", "Вақте лимити як модел тамом мешавад, BotDelus худкор ба модели қавии дигар мегузарад."] },
  },
  wallet_topup: {
    ru: { title: "Как пополнить баланс", minutes: 2, category: "Кошелёк", steps: [
      { text: "Укажите сумму в сомони." },
      { text: "Переведите ровно эту сумму по реквизитам ниже (Alif, Dushanbe City, Эсхата и др.)." },
      { text: "Сделайте скриншот чека, где видны сумма, получатель, дата и номер операции." },
      { text: "Загрузите чек. AI проверит его за несколько секунд; если что-то не совпадёт — чек проверит менеджер." },
    ], tips: ["Загружайте оригинальный скриншот — не обрезайте сумму и номер операции.", "Один чек можно использовать только один раз."] },
    en: { title: "How to top up the balance", minutes: 2, category: "Wallet", steps: [
      { text: "Enter the amount in TJS." },
      { text: "Transfer exactly this amount using the details below." },
      { text: "Take a screenshot of the receipt showing the amount, recipient, date and operation number." },
      { text: "Upload it. AI checks it in seconds; if anything doesn't match, a manager reviews it." },
    ], tips: ["Upload the original screenshot — don't crop the amount or operation number.", "Each receipt can be used only once."] },
    tg: { title: "Чӣ тавр тавозунро пур кардан мумкин", minutes: 2, category: "Ҳамён", steps: [
      { text: "Маблағро бо сомонӣ (TJS) ворид кунед." },
      { text: "Дақиқан ҳамин маблағро ба реквизитҳои зерин гузаронед (Alif, Dushanbe City, Эсхата ва ғ.)." },
      { text: "Скриншоти расидро гиред, ки маблағ, қабулкунанда, сана ва рақами амалиёт равшан бошанд." },
      { text: "Онро боргузорӣ кунед. AI дар чанд сония месанҷад; агар номувофиқатӣ бошад — менеҷер месанҷад." },
    ], tips: ["Скриншоти аслиро боргузорӣ кунед — маблағ ва рақами амалиётро набуред.", "Ҳар як расид танҳо як маротиба истифода мешавад."] },
  },
  wallet_bot: {
    ru: { title: "Группа менеджеров для проверки чеков", minutes: 5, category: "Кошелёк", steps: [
      { text: "Создайте отдельного бота в @BotFather (/newbot) — он будет присылать чеки менеджерам.", link: { label: "Открыть @BotFather", url: "https://t.me/BotFather" } },
      { text: "Создайте группу, добавьте туда менеджеров и этого бота, сделайте бота администратором." },
      { text: "Узнайте ID группы: добавьте в группу @RawDataBot — он покажет chat id (вида -1001234567890), затем удалите его." },
      { text: "В Back-End/.env впишите WALLET_TELEGRAM_BOT_TOKEN и WALLET_TELEGRAM_CHAT_ID, а также WALLET_RECIPIENT_MATCH (последние 4 цифры карты) для авто-проверки." },
      { text: "Запустите: python manage.py run_wallet_bot (на сервере с HTTPS — python manage.py setup_wallet_bot)." },
    ], tips: ["В группу приходят только сомнительные чеки — правильные AI подтверждает сам.", "Чтобы отклонить: «❌ Отклонить» → ответьте на сообщение бота причиной."] },
    en: { title: "Managers' group for checking receipts", minutes: 5, category: "Wallet", steps: [
      { text: "Create a separate bot in @BotFather (/newbot) — it sends receipts to managers.", link: { label: "Open @BotFather", url: "https://t.me/BotFather" } },
      { text: "Create a group, add your managers and this bot, make the bot an admin." },
      { text: "Get the group id: add @RawDataBot to the group — it shows the chat id (like -1001234567890), then remove it." },
      { text: "In Back-End/.env set WALLET_TELEGRAM_BOT_TOKEN and WALLET_TELEGRAM_CHAT_ID, plus WALLET_RECIPIENT_MATCH (last 4 card digits) for auto-checks." },
      { text: "Run: python manage.py run_wallet_bot (on an HTTPS server — python manage.py setup_wallet_bot)." },
    ], tips: ["Only doubtful receipts reach the group — AI confirms correct ones itself.", "To decline: “❌ Decline” → reply to the bot's message with the reason."] },
    tg: { title: "Гурӯҳи менеҷерҳо барои санҷиши расидҳо", minutes: 5, category: "Ҳамён", steps: [
      { text: "Дар @BotFather (/newbot) боти алоҳида созед — он расидҳоро ба менеҷерҳо мефиристад.", link: { label: "Кушодани @BotFather", url: "https://t.me/BotFather" } },
      { text: "Гурӯҳ созед, менеҷерҳо ва ин ботро илова кунед, ботро админ таъин намоед." },
      { text: "ID-и гурӯҳро ёбед: @RawDataBot-ро ба гурӯҳ илова кунед — он chat id-ро (мисли -1001234567890) нишон медиҳад, сипас хориҷ кунед." },
      { text: "Дар Back-End/.env WALLET_TELEGRAM_BOT_TOKEN ва WALLET_TELEGRAM_CHAT_ID, инчунин WALLET_RECIPIENT_MATCH (4 рақами охири корт)-ро гузоред." },
      { text: "Иҷро кунед: python manage.py run_wallet_bot (дар сервери HTTPS — python manage.py setup_wallet_bot)." },
    ], tips: ["Ба гурӯҳ танҳо расидҳои шубҳанок меоянд — расидҳои дурустро AI худаш тасдиқ мекунад.", "Барои рад: «❌ Рад кардан» → ба паёми бот бо сабабаш посух диҳед."] },
  },
};

export const GUIDE_IDS = Object.keys(G);

export function guide(id: string, lang: Lang): Guide | null {
  const item = G[id];
  return item ? (item[lang] ?? item.ru ?? item.en) : null;
}
