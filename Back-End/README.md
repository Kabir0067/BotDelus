# BotDelus — Backend API

**BotDelus** — платформа для создания AI-ботов без программирования (Telegram + чат-виджет для сайта).
Интерфейс, ответы API, письма и ответы AI полностью трёхъязычные: **English / Русский / Тоҷикӣ**.

Стек: Python 3.12 · Django 5.2 LTS · Django REST Framework · PostgreSQL 17 · Redis + Celery · drf-spectacular (Swagger) · SimpleJWT.

---

## Что внутри

| Модуль | Возможности |
|---|---|
| **Auth** (`apps/accounts`) | Регистрация по e-mail + OTP-код (только Gmail, красивые брендированные письма EN/RU/TG), вход, Google Sign-In (ID-token / code / access-token), refresh-ротация, выход, выход со всех устройств, «забыли пароль» (код → reset-token → новый пароль), смена пароля, смена почты по OTP, удаление аккаунта, журнал безопасности, блокировка после неудачных попыток. Пароль меняется → все JWT мгновенно недействительны (`token_version`). |
| **Workspaces** | Команды, роли Owner/Admin/Editor/Viewer, приглашения по e-mail, передача владения, API-ключи (`X-API-Key`), журнал аудита. |
| **Billing** | Тарифы Free / Pro / Business, 14 дней Pro бесплатно, лимиты (боты, сообщения, AI-запросы, участники), месячные счётчики. |
| **Bots** | Создание: пустой / из 19 шаблонов / **✨ Magic AI-конструктор** (описание словами → готовый бот). Telegram (токен @BotFather, webhook + локальный long-polling), веб-виджет, настройки AI, свои AI-ключи, контакты, заявки, CSV-экспорт. |
| **Knowledge** | База знаний: текст, PDF/DOCX/TXT/CSV/HTML, страницы сайта, FAQ. Поиск BM25 с морфологией RU/EN — работает без платных embedding-API. |
| **Flows** | Визуальный конструктор (формат React Flow): 17 блоков, студия `/команд`, каталог блоков для фронта, валидация с ошибками по каждому блоку (EN/RU/TG), автосохранение с защитой от конфликтов, публикация версий и откат. |
| **Runtime** | Движок сценариев для Telegram / сайта / тест-площадки, кнопки, вопросы с проверкой (телефон, e-mail, число, выбор), условия, переменные, AI-ответы, HTTP-запросы (SSRF-защита), заявки, передача оператору, паузы. Входящие (живой чат), рассылки, логи. |
| **AI Studio** | AI-ассистент (гид, репетитор, идеи, копирайтер, аналитик) со стримингом SSE, генератор идей ботов, инструменты текста (улучшить, сократить, перевести EN↔RU…), генератор FAQ и инструкций, подключение своих ключей (OpenAI, Claude, Gemini, DeepSeek, Mistral, xAI, Groq, OpenRouter, Together, Cerebras, Fireworks, Perplexity, любой OpenAI-совместимый). |
| **Analytics** | Дашборд, отчёт по боту (графики, конверсия, популярные вопросы, часы активности), **AI-отчёт** с рекомендациями, расход AI. |
| **Academy** | 3 курса × 3 урока (EN/RU) с тестами, прогресс, достижения, AI-репетитор по уроку. |
| **Каналы** | Telegram (личные чаты **и группы**), веб-виджет (с отправкой файлов), **WhatsApp Cloud API**, **Instagram Direct**. Один сценарий работает во всех каналах: кнопки автоматически превращаются в inline/reply-клавиатуру Telegram, кнопки/списки WhatsApp, quick replies Instagram. |
| **Медиа и голос** | Вопросы с типами фото / файл / голос / геолокация / телефон (кнопка «📱 Отправить номер»). **Голосовые сообщения превращаются в текст** (Groq Whisper) — бот понимает голос как обычный вопрос. Все файлы доступны в кабинете. |
| **Оплата в ботах** | Блок «Оплата»: **Telegram Stars ⭐** (без договора с банком) или карты через платёжного провайдера Telegram. Заказы, проверка pre-checkout, возврат Stars, аналитика оплат, ветки «оплачено / не оплачено». |
| **Автоматизация** | **Теги** контактов, **сегментированные** и **отложенные рассылки** (по тегам, языку, активности, заявкам, оплатам), **автоворонки** (цепочки сообщений по таймеру, запуск при первом сообщении или из сценария). |
| **Интеграции** | **Google Sheets** (сервисный аккаунт или вход через Google), **Bitrix24**, **amoCRM / Kommo**, **Webhook** с подписью HMAC (Zapier, Make, n8n, любая CRM). События: новая заявка, оплата, запрос оператора, новый контакт. Повторы при ошибках и журнал доставок. |
| **Оплата тарифов** | Счета, перевод на карту/счёт с загрузкой чека и проверкой администратором, **Stripe Checkout** с проверкой подписи вебхука, скидки 10% (6 мес.) и 20% (12 мес.). |
| **Staff** | Статистика платформы, пользователи, тарифы, каталог AI-моделей (приоритет, вкл/выкл), здоровье провайдеров, тест AI, лог писем, тест отправки письма. |

---

## Быстрый старт (локально, Windows)

```powershell
cd Back-End
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python manage.py migrate          # создаёт БД + тарифы + курсы + каталог AI-моделей
python manage.py createsuperuser
python manage.py runserver
```

* Swagger: <http://localhost:8000/api/docs/> · ReDoc: <http://localhost:8000/api/redoc/> · Admin: <http://localhost:8000/admin/>
* Файл `.env` уже создан (сгенерированы `SECRET_KEY` и `FIELD_ENCRYPTION_KEY`). Осталось вписать токены — см. ниже.
* Пока Gmail не настроен, письма печатаются в консоль (там же виден OTP-код).
* Локально SQLite + выполнение задач сразу (без Redis). В Docker — PostgreSQL + Redis + Celery.

## Куда вписать токены (`.env`)

| Переменная | Где взять |
|---|---|
| `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` | Google Cloud Console → APIs & Services → Credentials → **OAuth client ID** (Web application). В *Authorized JavaScript origins* — адрес фронтенда, в *Authorized redirect URIs* — `GOOGLE_REDIRECT_URI`. |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | Ваш Gmail и **App Password** (Google Account → Security → 2-Step Verification → App passwords). 16 символов, пробелы можно оставить. |
| *или* `GMAIL_API_REFRESH_TOKEN` | Если SMTP закрыт хостингом: `python manage.py gmail_oauth` (использует ваши Google client ID/secret) и `EMAIL_PROVIDER=gmail_api`. |
| `GROQ_API_KEYS` | <https://console.groq.com/keys>. Ключ пишется **сразу после `=`**: `GROQ_API_KEYS=gsk_xxx` (несколько — через запятую, ключи чередуются). Всё после ` #` — комментарий и не читается. |
| `OPENROUTER_API_KEYS` | <https://openrouter.ai/keys>. Так же: `OPENROUTER_API_KEYS=sk-or-v1-xxx`. |
| `TELEGRAM_WEBHOOK_BASE_URL` | Публичный **HTTPS**-адрес бэкенда. Локально — туннель (`cloudflared tunnel --url http://localhost:8000` или ngrok). |
| `FRONTEND_URL`, `BACKEND_URL`, `CORS_ALLOWED_ORIGINS` | Адреса фронтенда и API. |

Проверка AI после настройки: `GET /api/v1/ai/status/` → `"enabled": true`. После правки `.env` перезапустите сервер.

Проверка почты после настройки: `POST /api/v1/staff/emails/test/` (нужен staff-пользователь) — придёт тестовое письмо с кодом.

## Подключение каналов, оплат и интеграций (делает клиент в кабинете)

| Что | Как |
|---|---|
| **Telegram Stars** | Ничего не нужно: в блоке «Оплата» выберите валюту `XTR`. |
| **Оплата картой в Telegram** | @BotFather → ваш бот → Payments → выберите провайдера → скопируйте токен → `PATCH /bots/{id}/ {"telegram_payment_token": "..."}`. |
| **Бот в группах** | `PATCH /bots/{id}/ {"group_mode": "mentions"}` (отвечает на @упоминания, ответы и команды) или `"all"`. Для режима `all` в @BotFather выключите `/setprivacy`. |
| **WhatsApp** | developers.facebook.com → приложение → WhatsApp → Phone number ID + постоянный токен (System User) + App Secret → `POST /bots/{id}/channels/`. В ответе `webhook_url` и `verify_token` → вставьте в Meta (Webhooks → messages). |
| **Instagram** | Instagram API with Instagram Login → токен + App Secret → `POST /bots/{id}/channels/ {"kind": "instagram"}` → webhook так же. |
| **Google Sheets** | Вариант 1: создайте сервисный аккаунт, дайте ему доступ «Редактор» к таблице и вставьте JSON. Вариант 2: кнопка «Подключить Google» (`/integrations/google/authorize-url/` → `/integrations/google/connect/`). |
| **Bitrix24** | Разработчикам → Другое → Входящий вебхук (права CRM) → URL вебхука. |
| **amoCRM / Kommo** | Настройки → Интеграции → Создать интеграцию → долгосрочный токен + поддомен. |
| **Webhook** | Любой URL; проверяйте заголовок `X-BotDelus-Signature: sha256=HMAC(signing_secret, тело)`. |

Автоворонки и отложенные рассылки работают через планировщик Celery Beat (каждую минуту) — в Docker он уже запущен (`beat`). Локально без Redis запустите во втором терминале: `python manage.py run_scheduler`.

---

## 💰 Кошелёк: деньги, коины и приглашения

* У каждого пользователя **два баланса**: деньги (`WALLET_CURRENCY`, по умолчанию TJS) и **коины**.
* **Приглашения**: личная ссылка `…/auth/register?ref=КОД`. Когда друг регистрируется (почтой или Google) и подтверждает
  e-mail, пригласивший получает `REFERRAL_REWARD_COINS`, друг — `REFERRAL_WELCOME_COINS`. Защита: награда один раз,
  только за подтверждённых людей, не больше `REFERRAL_DAILY_LIMIT` в день.
* **Обмен** коинов на деньги: `WALLET_COINS_PER_UNIT` коинов = 1 TJS (`POST /wallet/convert/`).
* **Пополнение чеком** (`POST /wallet/topups/`):
  1. AI (vision, самые быстрые модели Gemini Flash-Lite, ~2–4 с) **читает** чек: сумма, валюта, получатель, дата, номер операции,
     признаки редактирования.
  2. Сервер **сам решает** по строгим правилам: сумма совпадает, получатель совпадает с `WALLET_RECIPIENT_MATCH`, дата свежая,
     номер операции не использован, файл не загружался раньше, сумма ≤ `WALLET_AI_MAX_AUTO_AMOUNT`. Всё совпало → деньги
     зачислены, клиенту красивое письмо.
  3. Сомнения или AI недоступен → чек уходит в **Telegram-группу менеджеров** с кнопками ✅ Принять / ❌ Отклонить. При
     отклонении бот просит ответить причиной — она попадает клиенту в письмо и в кошелёк.
  Запуск бота проверки: локально `python manage.py run_wallet_bot`, на сервере с HTTPS — `python manage.py setup_wallet_bot`.
* **Оплата тарифа с баланса**: в `POST /billing/checkout/` провайдер `wallet` — тариф активируется сразу
  (курс `WALLET_RATE_FROM_BILLING`).

## 🤖 Меню команд и профиль Telegram-бота

`GET/PUT /bots/{id}/telegram/profile/` — команды для кнопки «Меню», описание («Что умеет этот бот?») и короткое описание.
Сохраняется и сразу отправляется в Telegram (`setMyCommands`, `setMyDescription`, `setMyShortDescription`), а также при
каждом подключении и публикации.

---

## 🎬 Демо для презентации

* **Кнопка «Посмотреть живое демо»** на лендинге и странице входа открывает готовый аккаунт за ~3 секунды: 3 опубликованных
  бота (кофейня, салон, автосервис), сотни клиентов и диалогов, заявки, оплаты, операторские чаты и статистика за 60 дней.
  Включается `DEMO_MODE_ENABLED=true` (по умолчанию включено только в разработке). Демо-аккаунты удаляются через
  `DEMO_TTL_HOURS` (24 ч) автоматически или командой `python manage.py cleanup_demo`.
* **Заполнить свой аккаунт** для показа руководству: `python manage.py seed_demo --email you@company.com --language ru`.

## 🧩 Любой бот без программирования

Конструктор, AI-агент и шаблоны собирают сценарий из разделов меню — каждый компилируется в 100% валидный граф:

| Тип раздела | Что делает |
|---|---|
| `info`, `contact`, `link` | Текст, контакты, кнопка-ссылка |
| `faq`, `ai` | AI отвечает по базе знаний |
| `lead` | Форма заявки (имя, телефон, e-mail, дата, город, гости, услуга…) |
| `catalog` | Каталог товаров/тарифов → заказ (заявка на любом канале или оплата в Telegram) |
| `booking` | Запись: выбор услуги → дата и время → контакты |
| `quiz` | Квиз из 2–6 вопросов с вариантами → квалифицированная заявка со всеми ответами |
| `payment` | Оплата Telegram Stars / картой |
| `handoff` | Передача живому оператору |

**19 отраслевых шаблонов** (RU/EN) с готовыми FAQ и AI-инструкциями: поддержка, заявки, ресторан, магазин, AI-ассистент,
запись в клинику, опросы, онлайн-школа, платная услуга, салон красоты, автосервис, недвижимость, фитнес, отель, цветы,
турагентство, HR, мероприятия и билеты, юридические услуги.

Клиенты пишут как удобно — бот понимает: варианты ответа принимаются в любом регистре, с другим тире, без эмодзи, номером
или частью фразы («хочу купить» → «Купить»); поиск по базе знаний прощает опечатки («во скока открываетес»).

## 🛡 Стабильность

* **Нагрузочный тест** (`python scripts/loadtest.py --bot <id> --users 60`): клиенты одновременно пишут боту через виджет.
  На ноутбуке (dev-сервер + SQLite): 60 одновременных клиентов, 540 запросов — **0 ошибок**, медиана 191 мс. Для SQLite
  включены WAL и `IMMEDIATE`-транзакции (до этого были ошибки «database is locked»). В production — PostgreSQL + gunicorn.
* **Мониторинг ошибок**: `SENTRY_DSN=...` — ошибки сервера и Celery уходят в Sentry (без персональных данных).
* **Резервные копии**: сервис `backup` в Docker делает `pg_dump` каждый день в `./backups` (7 последних дней, по дню недели).
* **CI**: `.github/workflows/ci.yml` — тесты, проверка миграций и схемы API, сборка фронтенда и проверка переводов на каждый push.
* **Health-check**: `GET /health/` → состояние БД и кэша (503 при сбое).

## 🚀 Развёртывание одной командой

```bash
cd Back-End
cp .env.example .env          # заполните SECRET_KEY, POSTGRES_PASSWORD, домены, ключи
docker compose up -d --build  # API, worker, beat, PostgreSQL, Redis, бэкапы и веб-приложение (nginx) на порту 80
```

---

## 🤖 AI-агент «BotDelus Architect» — бот под ключ из диалога

Пользователь просто пишет о своём бизнесе, а агент сам:

1. задаёт 1–2 уточняющих вопроса (с кнопками быстрых ответов) — или сразу строит, если описания достаточно;
2. **проектирует и собирает бота**: меню, тексты, формы заявок, оплату (Telegram Stars / карты), передачу оператору, FAQ, AI-инструкции;
3. правит бота по словам («добавь кнопку Акции», «сделай приветствие теплее»), пополняет базу знаний фактами клиента;
4. **просит токен Telegram** в защищённом поле: токен уходит прямо на сервер (шифруется), модели он **никогда не передаётся**;
   токен, случайно вставленный в обычное сообщение, автоматически скрывается;
5. подключает Telegram и **публикует** бота — в ответе ссылка `t.me/...`.

Как устроено: модель только **планирует** (JSON: ответ + действия `build`, `update_spec`, `add_faq`, `add_knowledge`,
`publish`), а платформа сама выполняет и проверяет каждое действие — сценарий компилируется детерминированно, поэтому
всегда валиден. Ручные правки в конструкторе защищены: агент спросит подтверждение перед пересборкой.
Если AI недоступен или ключи не заданы, агент работает в **режиме мастера**: всё равно соберёт бота по шаблону,
подключит Telegram и опубликует.

| Метод | Путь | Назначение |
|---|---|---|
| `POST` | `/api/v1/ai/agent/sessions/` | Новый проект (`{"bot_id"?: "..."}` — улучшить существующего бота) |
| `GET` | `/api/v1/ai/agent/sessions/` · `/{id}/` | Проекты · диалог + статус бота + прогресс запуска |
| `POST` | `/api/v1/ai/agent/sessions/{id}/messages/` | `{"content": "..."}` или `{"secret": {"field": "telegram_token", "value": "..."}}` |
| `DELETE` | `/api/v1/ai/agent/sessions/{id}/` | Удалить диалог (бот остаётся) |

---

## Как работает AI (Gemini + Groq + OpenRouter, бесплатные модели)

> **Важно:** после изменения `.env` перезапустите сервер — ключи читаются только при запуске.
> Ключ пишется сразу после `=`: `GEMINI_API_KEY=…`, `GROQ_API_KEYS=…`, `OPENROUTER_API_KEYS=…` (можно несколько через запятую).

* **Gemini** (Google AI Studio) добавлен третьим провайдером: модели берутся из списка Google автоматически (2.5 → 3.x → 4,
  pro / flash / flash-lite), они же читают чеки (vision).
* Список моделей обновляется **сам в фоне** раз в `AI_MODEL_SYNC_HOURS` — Celery не нужен.
* Если у ключа нет бесплатной квоты на модель (ответ `limit: 0`) или квота дня кончилась — модель **блокируется в базе**
  до сброса (переживает перезапуск); модели, которые Google/Groq убрали (404), не возвращаются при синхронизации.
* **Самообучение**: модели, которые часто ошибаются, опускаются в рейтинге, надёжные поднимаются.
* Таймаут одной попытки `AI_REQUEST_TIMEOUT` = 30 с, общий бюджет ответа `AI_TOTAL_BUDGET_SECONDS` = 90 с.

1. **Каталог моделей** обновляется сам: при запуске и каждые `AI_MODEL_SYNC_HOURS` часов (`python manage.py sync_ai_models`) — все бесплатные текстовые модели Groq и OpenRouter (аудио, TTS, guard-модели исключаются).
2. Модели обоих провайдеров сортируются **по силе** (кураторские оценки + эвристика по семейству и размеру модели).
3. Каждый запрос идёт по списку сверху вниз:
   * лимит (429) → охлаждение этой модели/ключа на `Retry-After`, сразу пробуется **следующий ключ**, затем следующая модель;
   * модель удалена (404 / decommissioned) → модель автоматически выключается до следующей синхронизации;
   * ошибка сервера / таймаут → экспоненциальное охлаждение и переход дальше;
   * неверный ответ (например, сломанный JSON) → следующая модель.
4. Если недоступно вообще всё: ассистент отвечает из встроенной справки, генератор идей и Magic-конструктор используют шаблоны, боты отвечают из FAQ — **пользователь никогда не остаётся без ответа**.
5. Пользователь не видит, какая модель ответила («BotDelus AI»). Всё логируется в `AIRequestLog` с трассировкой попыток (`/api/v1/staff/ai/logs/`).

Порядок можно менять: `AI_PINNED_MODELS`, `AI_EXCLUDED_MODELS` или в админке (поле `score`, вкл/выкл).

---

## Архитектура базы данных

* UUID-ключи у всех публичных сущностей (нельзя перебирать id), BigAutoField у высоконагруженных таблиц (сообщения, логи, счётчики).
* Индексы под каждый частый запрос, уникальные и условные ограничения (например, один Telegram-бот = один бот BotDelus).
* Soft-delete для рабочих пространств и ботов, неизменяемые версии сценариев.
* Секреты (токены Telegram, AI-ключи клиентов) шифруются Fernet с поддержкой ротации ключей.
* Предагрегированная статистика `DailyStat` — дашборды без тяжёлых запросов.

```mermaid
erDiagram
    User ||--o{ Membership : has
    Workspace ||--o{ Membership : has
    Workspace ||--|| Subscription : has
    Plan ||--o{ Subscription : defines
    Workspace ||--o{ Bot : owns
    Workspace ||--o{ APIKey : has
    Workspace ||--o{ AICredential : has
    Bot ||--|| Flow : "draft graph"
    Bot ||--o{ FlowVersion : "published versions"
    Bot ||--o{ KnowledgeSource : trained_on
    KnowledgeSource ||--o{ KnowledgeChunk : split_into
    Bot ||--o{ FAQEntry : has
    Bot ||--o{ Contact : talks_to
    Contact ||--o{ Conversation : has
    Conversation ||--o{ Message : contains
    Bot ||--o{ Lead : collects
    Bot ||--o{ Broadcast : sends
    Bot ||--o{ DailyStat : aggregates
    User ||--o{ AssistantThread : chats
    AssistantThread ||--o{ AssistantMessage : contains
    Course ||--o{ Lesson : has
    User ||--o{ LessonProgress : tracks
```

---

## Для фронтенда

**Заголовки:** `Authorization: Bearer <access>`, `Accept-Language: en|ru`, `X-Workspace-Id: <uuid>` (необязательно).

**Формат ошибок (всегда одинаковый):**
```json
{"error": {"code": "auth.invalid_credentials", "message": "Неверная почта или пароль.",
           "fields": null, "status": 401, "request_id": "..."}}
```

**Регистрация:** `POST /auth/register/` → письмо с кодом → `POST /auth/verify-email/` → `{user, tokens, workspace}`.
Повтор кода: `POST /auth/resend-code/` (поле `resend_in` — сколько секунд ждать).
**Сброс пароля:** `POST /auth/password/forgot/` → `POST /auth/password/verify-code/` → `POST /auth/password/reset/` (с `reset_token`).
**Google:** конфиг `GET /auth/google/config/`; кнопка Google Identity Services → `POST /auth/google/ {"credential": "..."}`;
popup с `flow: "auth-code"` → `{"code": "...", "redirect_uri": "postmessage"}`; implicit → `{"access_token": "..."}`.

**Конструктор:** блоки — `GET /flows/node-types/`, шаблоны — `GET /flows/templates/`, черновик — `GET/PUT /bots/{id}/flow/` (с `revision`), проверка — `POST /bots/{id}/flow/validate/`, тест — `POST /bots/{id}/playground/`, публикация — `POST /bots/{id}/publish/`.

**Стриминг ассистента:** `POST /ai/assistant/threads/{id}/messages/ {"content": "...", "stream": true}` → `text/event-stream` с событиями `meta`, `delta`, `done`.

**Виджет на сайт клиента:** `<script src="https://API/widget/<bot_id>.js" async></script>` (включите `web_enabled` и опубликуйте бота).

---

## Тесты

```powershell
python manage.py test tests
python manage.py spectacular --validate --fail-on-warn --file schema.yaml
```
69 тестов: OTP и пароли, Google, JWT-отзыв, AI-фолбэк (429/404/таймауты/ротация ключей/стриминг/синхронизация каталога), шаблоны, движок, Telegram (кнопка телефона, оплата Stars с pre-checkout и возвратом, голос → текст, группы), WhatsApp и Instagram (подписи, кнопки, дедупликация), сегменты, отложенные рассылки, автоворонки, Google Sheets / Bitrix24 / amoCRM / подписанный webhook, оплата тарифов (чек + Stripe), веб-виджет с файлами, права доступа, лимиты, полнота переводов EN/RU и вызов всех 194 операций Swagger без ошибок 500.

## Production (Docker)

```bash
cp .env.example .env      # заполните, DEBUG=false, ALLOWED_HOSTS=api.ваш-домен, BACKEND_URL=https://api.ваш-домен
docker compose up -d --build
docker compose exec web python manage.py createsuperuser
```
Сервисы: `web` (gunicorn), `worker` (Celery), `beat` (расписание: синхронизация AI-моделей, тарифы, очистка), `db`, `redis`.
Пример Nginx (с отключённой буферизацией для SSE): `infrastructure/nginx/botdelus.conf`.

**Чек-лист перед запуском:** `DEBUG=false`, надёжные `SECRET_KEY`/`POSTGRES_PASSWORD`, резервная копия `FIELD_ENCRYPTION_KEY`, HTTPS, `ALLOWED_HOSTS`/`CORS_ALLOWED_ORIGINS`, Gmail App Password, ключи Groq/OpenRouter, `TELEGRAM_WEBHOOK_BASE_URL`, бэкапы PostgreSQL, мониторинг логов.
