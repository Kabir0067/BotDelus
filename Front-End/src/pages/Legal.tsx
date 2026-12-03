import { ArrowLeft, FileText, ShieldCheck } from "lucide-react";
import { Link, useParams } from "react-router-dom";
import { AuroraBackground, LanguageSwitcher, Logo } from "@/components/ui";
import { useLang, useT } from "@/lib/i18n";

type Doc = { title: string; updated: string; sections: { h: string; p: string[] }[] };

const DOCS: Record<string, Record<"ru" | "en", Doc> & { tg?: Doc }> = {
  privacy: {
    ru: {
      title: "Политика конфиденциальности", updated: "Редакция от 25 ноября 2026 г.",
      sections: [
        { h: "1. Кто мы", p: ["BotDelus — платформа для создания чат-ботов. Оператор персональных данных — компания, указанная в разделе «Контакты» (далее — «мы»)."] },
        { h: "2. Какие данные мы собираем", p: ["Данные аккаунта: имя, e-mail, язык, часовой пояс; при входе через Google — идентификатор и e-mail Google-аккаунта.",
          "Данные ботов: сценарии, тексты, база знаний, настройки каналов. Токены Telegram, WhatsApp, Instagram и платёжных провайдеров хранятся только в зашифрованном виде.",
          "Данные клиентов ваших ботов (контакты, переписка, заявки, заказы) обрабатываются нами по вашему поручению — вы остаётесь их владельцем.",
          "Технические данные: IP-адрес, тип браузера, журналы безопасности (входы, смена пароля)."] },
        { h: "3. Зачем мы их используем", p: ["Чтобы предоставлять сервис, работать вашим ботам, отправлять коды подтверждения и важные уведомления, защищать аккаунты от взлома и улучшать продукт.",
          "Мы не продаём персональные данные и не используем переписку ваших клиентов для рекламы."] },
        { h: "4. Искусственный интеллект", p: ["Для ответов AI фрагменты переписки и базы знаний передаются AI-провайдерам (Groq, OpenRouter или подключённым вами сервисам) только для формирования ответа. Секретные токены никогда не передаются AI-моделям."] },
        { h: "5. Хранение и защита", p: ["Пароли хранятся в виде криптографических хешей, секреты — в зашифрованном виде, доступ к данным ограничен ролями. Вы можете удалить аккаунт в настройках — данные будут удалены, за исключением случаев, когда закон требует их хранить."] },
        { h: "6. Ваши права", p: ["Вы можете получить, исправить, выгрузить (CSV) или удалить свои данные, а также отозвать согласие. Напишите нам — ответим в течение 30 дней."] },
        { h: "7. Контакты", p: ["E-mail: [ваш e-mail для запросов о данных]. Адрес: [юридический адрес компании]."] },
      ],
    },
    en: {
      title: "Privacy Policy", updated: "Version of November 25, 2026",
      sections: [
        { h: "1. Who we are", p: ["BotDelus is a chatbot building platform. The data controller is the company listed under “Contacts” (“we”)."] },
        { h: "2. Data we collect", p: ["Account data: name, e-mail, language, time zone; with Google sign-in — your Google account ID and e-mail.",
          "Bot data: scenarios, texts, knowledge base, channel settings. Telegram, WhatsApp, Instagram and payment provider tokens are stored encrypted only.",
          "Data of your bots' customers (contacts, chats, leads, orders) is processed on your behalf — you remain its owner.",
          "Technical data: IP address, browser type, security logs (sign-ins, password changes)."] },
        { h: "3. Why we use it", p: ["To provide the service, run your bots, send verification codes and important notices, protect accounts and improve the product.",
          "We never sell personal data and never use your customers' conversations for advertising."] },
        { h: "4. Artificial intelligence", p: ["To generate AI answers, fragments of conversations and the knowledge base are sent to AI providers (Groq, OpenRouter or services you connect) only to produce the answer. Secret tokens are never sent to AI models."] },
        { h: "5. Storage and security", p: ["Passwords are stored as cryptographic hashes, secrets are encrypted, access is role-based. You can delete your account in Settings — data is erased unless the law requires us to keep it."] },
        { h: "6. Your rights", p: ["You can access, correct, export (CSV) or delete your data and withdraw consent. Write to us — we reply within 30 days."] },
        { h: "7. Contacts", p: ["E-mail: [your data-request e-mail]. Address: [company legal address]."] },
      ],
    },
    tg: {
      title: "Сиёсати махфият", updated: "Таҳрири 25 ноябри соли 2026",
      sections: [
        { h: "1. Мо кистем", p: ["BotDelus — платформаи сохтани чат-ботҳо. Оператори маълумоти шахсӣ ширкате мебошад, ки дар бахши «Тамос» нишон дода шудааст (минбаъд — «мо»)."] },
        { h: "2. Кадом маълумотро мо ҷамъоварӣ мекунем", p: ["Маълумоти ҳисоб: ном, e-mail, забон, минтақаи вақт; ҳангоми воридшавӣ бо Google — идентификатор ва e-mail-и Google.",
          "Маълумоти ботҳо: сенарияҳо, матнҳо, пойгоҳи дониш, танзимоти каналҳо. Токенҳои Telegram, WhatsApp, Instagram ва провайдерҳои пардохт танҳо дар шакли рамзгузоришуда нигоҳ дошта мешаванд.",
          "Маълумоти муштариёни ботҳои шумо (тамосҳо, сӯҳбатҳо, дархостҳо, фармоишҳо) бо супориши шумо коркард мешаванд — соҳиби онҳо шумо мемонед.",
          "Маълумоти техникӣ: суроғаи IP, намуди браузер, журналҳои амният (воридшавӣ, ивази парол)."] },
        { h: "3. Чаро мо онро истифода мебарем", p: ["Барои пешниҳоди хизмат, кори муназзами ботҳои шумо, фиристодани рамзҳои тасдиқ ва огоҳиномаҳои муҳим, ҳифзи ҳисобҳо ва беҳтарсозии маҳсулот.",
          "Мо маълумоти шахсиро намефурӯшем ва сӯҳбати муштариёнатонро барои таблиғ истифода намебарем."] },
        { h: "4. Зеҳни сунъӣ (AI)", p: ["Барои посухҳои AI порчаҳои сӯҳбат ва пойгоҳи дониш танҳо барои тартиб додани ҷавоб ба провайдерҳои AI (Groq, OpenRouter, Gemini ё хизматҳои пайвасткардаи шумо) фиристода мешаванд. Токенҳои махфӣ ҳеҷ гоҳ ба моделҳои AI фиристода намешаванд."] },
        { h: "5. Нигоҳдорӣ ва ҳифз", p: ["Паролҳо бо хешҳои криптографӣ нигоҳ дошта мешаванд, асрор рамзгузорӣ мешавад, дастрасӣ бо нақшҳо маҳдуд аст. Шумо метавонед ҳисобро дар Танзимот нест кунед — маълумот пок карда мешавад, ба истиснои ҳолатҳое, ки қонун нигоҳдориро талаб кунад."] },
        { h: "6. Ҳуқуқҳои шумо", p: ["Шумо метавонед маълумоти худро бинед, ислоҳ кунед, содир (CSV) ё нест намоед ва розигиро бекор кунед. Ба мо нависед — дар давоми 30 рӯз посух медиҳем."] },
        { h: "7. Тамос", p: ["E-mail: [e-mail барои дархостҳои маълумот]. Суроға: [суроғаи ҳуқуқии ширкат]."] },
      ],
    },
  },
  terms: {
    ru: {
      title: "Пользовательское соглашение", updated: "Редакция от 25 ноября 2026 г.",
      sections: [
        { h: "1. Предмет", p: ["BotDelus предоставляет онлайн-сервис для создания, публикации и управления чат-ботами. Регистрируясь, вы принимаете эти условия."] },
        { h: "2. Аккаунт", p: ["Вы отвечаете за сохранность пароля и за действия в вашем аккаунте и рабочих пространствах. Сообщайте нам о подозрительной активности."] },
        { h: "3. Допустимое использование", p: ["Запрещено использовать ботов для спама, мошенничества, распространения незаконного контента, обхода правил Telegram, WhatsApp, Instagram и платёжных систем. Мы можем приостановить бота, нарушающий эти правила."] },
        { h: "4. Контент и данные", p: ["Сценарии, тексты и данные ваших клиентов принадлежат вам. Вы отвечаете за законность обработки данных ваших клиентов и наличие необходимых согласий."] },
        { h: "5. Тарифы и оплата", p: ["Бесплатный тариф и пробный период Pro предоставляются как есть. Платные тарифы оплачиваются заранее за выбранный период; лимиты указаны на странице тарифов."] },
        { h: "6. AI-ответы", p: ["Ответы AI формируются автоматически и могут содержать неточности. Проверяйте важную информацию в базе знаний бота."] },
        { h: "7. Ответственность", p: ["Сервис предоставляется «как есть». Мы делаем всё возможное для стабильной работы, но не отвечаем за перебои сторонних платформ (Telegram, Meta, AI-провайдеров)."] },
        { h: "8. Контакты", p: ["E-mail поддержки: [support e-mail]. Реквизиты: [юридические данные компании]."] },
      ],
    },
    en: {
      title: "Terms of Service", updated: "Version of November 25, 2026",
      sections: [
        { h: "1. Subject", p: ["BotDelus provides an online service to build, publish and manage chatbots. By signing up you accept these terms."] },
        { h: "2. Account", p: ["You are responsible for keeping your password safe and for activity in your account and workspaces. Tell us about suspicious activity."] },
        { h: "3. Acceptable use", p: ["Bots must not be used for spam, fraud, illegal content or to bypass the rules of Telegram, WhatsApp, Instagram or payment systems. We may suspend bots that break these rules."] },
        { h: "4. Content and data", p: ["Your scenarios, texts and your customers' data belong to you. You are responsible for lawful processing of your customers' data and for obtaining consents."] },
        { h: "5. Plans and payment", p: ["The free plan and the Pro trial are provided as is. Paid plans are prepaid for the chosen period; limits are listed on the pricing page."] },
        { h: "6. AI answers", p: ["AI answers are generated automatically and may contain inaccuracies. Keep important facts in the bot's knowledge base."] },
        { h: "7. Liability", p: ["The service is provided “as is”. We do our best to keep it stable but are not liable for outages of third-party platforms (Telegram, Meta, AI providers)."] },
        { h: "8. Contacts", p: ["Support e-mail: [support e-mail]. Company details: [legal details]."] },
      ],
    },
    tg: {
      title: "Шартномаи корбарӣ", updated: "Таҳрири 25 ноябри соли 2026",
      sections: [
        { h: "1. Мавзӯи шартнома", p: ["BotDelus хизмати онлайнро барои сохтан, нашр ва идораи чат-ботҳо пешниҳод мекунад. Бо сабти ном шумо ин шартҳоро қабул мекунед."] },
        { h: "2. Ҳисоб", p: ["Шумо барои нигаҳдории парол ва амалҳо дар ҳисоб ва фазоҳои кории худ масъул ҳастед. Дар бораи фаъолияти шубҳанок ба мо хабар диҳед."] },
        { h: "3. Истифодаи иҷозатдодашуда", p: ["Истифодаи ботҳо барои спам, қаллобӣ, мундариҷаи ғайриқонунӣ ё вайрон кардани қоидаҳои Telegram, WhatsApp, Instagram ва низомҳои пардохт манъ аст. Мо метавонем боти қоидавайронкунандаро боздорем."] },
        { h: "4. Мундариҷа ва маълумот", p: ["Сенарияҳо, матнҳо ва маълумоти муштариёни шумо ба шумо тааллуқ доранд. Шумо барои коркарди қонунии маълумоти муштариёнатон ва гирифтани розигӣ масъул ҳастед."] },
        { h: "5. Тарофаҳо ва пардохт", p: ["Тарофаи ройгон ва давраи санҷишии Pro чи тавре ки ҳаст пешниҳод мешаванд. Тарофаҳои пулакӣ пешакӣ барои давраи интихобшуда пардохт мешаванд; маҳдудиятҳо дар саҳифаи тарофаҳо оварда шудаанд."] },
        { h: "6. Посухҳои AI", p: ["Посухҳои AI худкор тавлид мешаванд ва метавонанд носаҳеҳӣ дошта бошанд. Маълумоти муҳимро дар пойгоҳи дониши бот санҷед."] },
        { h: "7. Масъулият", p: ["Хизмат «чи тавре ки ҳаст» пешниҳод мегардад. Мо барои кори устувор кӯшиш мекунем, вале барои қатъшавии платформаҳои сеюм (Telegram, Meta, провайдерҳои AI) ҷавобгар нестем."] },
        { h: "8. Тамос", p: ["Почтаи дастгирӣ: [support e-mail]. Маълумоти ширкат: [маълумоти ҳуқуқӣ]."] },
      ],
    },
  },
};

export default function Legal() {
  const t = useT();
  const lang = useLang();
  const { doc = "privacy" } = useParams();
  const content = (DOCS[doc] ?? DOCS.privacy)[lang] ?? (DOCS[doc] ?? DOCS.privacy).ru;
  const Icon = doc === "terms" ? FileText : ShieldCheck;
  return (
    <div className="relative min-h-screen px-5 py-8">
      <AuroraBackground />
      <div className="mx-auto max-w-3xl">
        <div className="mb-8 flex items-center justify-between">
          <Link to="/"><Logo /></Link>
          <LanguageSwitcher compact />
        </div>
        <Link to="/" className="btn-ghost btn-sm -ml-2 mb-4"><ArrowLeft className="h-4 w-4" />{t("legal.back")}</Link>
        <article className="glass-strong glass-shine p-6 md:p-10">
          <div className="mb-6 flex items-center gap-3">
            <span className="grid h-12 w-12 place-items-center rounded-2xl bg-gradient-to-br from-brand-500 to-aqua-500 text-white"><Icon className="h-6 w-6" /></span>
            <div>
              <h1 className="text-2xl font-bold text-white md:text-3xl">{content.title}</h1>
              <p className="text-sm text-slate-400">{content.updated}</p>
            </div>
          </div>
          <div className="space-y-6">
            {content.sections.map((section) => (
              <section key={section.h}>
                <h2 className="mb-2 font-sans text-lg font-semibold text-white">{section.h}</h2>
                {section.p.map((para, i) => <p key={i} className="mb-2 text-[15px] leading-relaxed text-slate-300">{para}</p>)}
              </section>
            ))}
          </div>
          <div className="mt-8 flex gap-4 border-t border-white/10 pt-5 text-sm">
            <Link to="/legal/privacy" className="text-brand-300 hover:text-brand-200">{t("legal.privacy")}</Link>
            <Link to="/legal/terms" className="text-brand-300 hover:text-brand-200">{t("legal.terms")}</Link>
          </div>
        </article>
      </div>
    </div>
  );
}
