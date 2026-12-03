<div align="center">

<br />

<img src="Front-End/public/favicon.svg" alt="BotDelus Logo" width="84" height="84" />

<h1>Bot<span style="color:#7c6cff;">Delus</span></h1>

<p>
  <strong>No-Code AI Chatbot SaaS Platform for Telegram, WhatsApp, Instagram &amp; Web</strong>
</p>

<p>
  Describe your business in a single sentence — BotDelus AI designs the conversation flow, writes copy &amp; FAQ, configures custom <code>/commands</code>, trains on your documents, accepts Telegram Stars / card payments, and dispatches leads straight to your CRM.
</p>

<p>
  <img src="https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white" alt="Python 3.12" />
  <img src="https://img.shields.io/badge/Django-5.2_LTS-092E20?style=for-the-badge&logo=django&logoColor=white" alt="Django 5.2" />
  <img src="https://img.shields.io/badge/React-18.3-61DAFB?style=for-the-badge&logo=react&logoColor=black" alt="React 18" />
  <img src="https://img.shields.io/badge/TypeScript-5.7-3178C6?style=for-the-badge&logo=typescript&logoColor=white" alt="TypeScript" />
  <img src="https://img.shields.io/badge/Tailwind-3.4-06B6D4?style=for-the-badge&logo=tailwindcss&logoColor=white" alt="Tailwind CSS" />
  <img src="https://img.shields.io/badge/Docker-Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker" />
</p>

<p>
  <img src="https://img.shields.io/badge/Languages-English_%7C_Русский_%7C_Тоҷикӣ-7c6cff?style=flat-square" alt="Trilingual" />
  <img src="https://img.shields.io/badge/AI_Failover-Groq_%2B_OpenRouter_%2B_Gemini-22d3ee?style=flat-square" alt="Multi-AI Router" />
  <img src="https://img.shields.io/badge/Live_Demo-bot.delus.tech-10b981?style=flat-square" alt="Live Site" />
</p>

<p>
  <a href="#-key-capabilities">Capabilities</a> •
  <a href="#-architecture">Architecture</a> •
  <a href="#-zero-downtime-multi-ai-router">Multi-AI Router</a> •
  <a href="#-quick-start-local">Local Setup</a> •
  <a href="#-one-command-production-deploy">Production Deploy</a>
</p>

</div>

<hr />

<h2>✨ Why BotDelus?</h2>

<table>
  <tr>
    <td width="50%" valign="top">
      <h3>🪄 Magic AI Builder &amp; Architect Agent</h3>
      <p>Turn a plain-language prompt into a full multi-step flow graph, custom <code>/commands</code>, system prompt, and FAQ in seconds — or refine interactively with the streaming <strong>AI Architect Agent</strong>.</p>
    </td>
    <td width="50%" valign="top">
      <h3>⚡ Zero-Downtime Multi-AI Failover</h3>
      <p>Automatically syncs 30+ free chat &amp; reasoning models across <strong>Groq</strong>, <strong>OpenRouter</strong>, and <strong>Google Gemini</strong>. When one model hits a rate limit, cooldown tracking instantly routes to the next best model with zero downtime.</p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>🧩 Visual Flow Studio &amp; <code>/Commands</code></h3>
      <p>React Flow canvas with <strong>17 node types</strong>, block search, undo/redo, auto-arrange, optimistic locking, version rollback, <strong>19 industry templates</strong>, and an integrated <strong><code>/Command</code> Studio</strong> that syncs straight to Telegram's Menu button.</p>
    </td>
    <td width="50%" valign="top">
      <h3>🌐 Full Trilingual UX &amp; Voice AI</h3>
      <p>Every UI string, validation message, email template, knowledge chunk, AI prompt, and Academy lesson works natively in <strong>English</strong>, <strong>Russian (Русский)</strong>, and <strong>Tajik (Тоҷикӣ)</strong> — plus voice-to-text understanding via Groq Whisper.</p>
    </td>
  </tr>
  <tr>
    <td width="50%" valign="top">
      <h3>💳 Wallet, AI Receipt OCR &amp; Telegram Stars</h3>
      <p>Accept <strong>Telegram Stars (XTR)</strong> or card payments directly in chat, plus an integrated TJS Wallet with referral coins, <strong>AI vision receipt verification</strong>, Telegram manager review group, and an in-app <strong>Staff Admin Dashboard</strong>.</p>
    </td>
    <td width="50%" valign="top">
      <h3>🔗 Omnichannel &amp; CRM Automation</h3>
      <p>Build once and publish across <strong>Telegram</strong> (private chats &amp; groups), <strong>WhatsApp Cloud API</strong>, <strong>Instagram Direct</strong>, and an embeddable <strong>Website Chat Widget</strong> — synced to Google Sheets, Bitrix24, amoCRM &amp; HMAC webhooks.</p>
    </td>
  </tr>
</table>

<hr />

<h2 id="-architecture">🏗️ Architecture</h2>

```mermaid
flowchart LR
    U[Clients: Telegram / WhatsApp / Instagram / Web Widget] --> N[Host Nginx + Let's Encrypt TLS]
    W[Creators & Admins: React 18 SPA] --> N
    N --> FE[Frontend Container · Nginx + Vite Dist]
    FE --> API[Django 5.2 + DRF + Gunicorn gthread]
    API --> DB[(SQLite WAL / PostgreSQL 17)]
    API --> RD[(Redis 7 Cache + Broker)]
    RD --> CW[Celery Worker & Beat Scheduler]
    API --> AI[Multi-AI Router: Groq / OpenRouter / Gemini]
    API --> CRM[CRM & Integrations: Sheets / Bitrix24 / amoCRM / Webhooks]
```

<hr />

<h2 id="-zero-downtime-multi-ai-router">🧠 Zero-Downtime Multi-AI Router</h2>

<p>BotDelus never fails on a single provider outage or free-tier quota limit:</p>

<ul>
  <li><strong>Live Model Discovery:</strong> Periodically queries Groq, OpenRouter (all zero-cost chat/multimodal models), and Gemini APIs via <code>sync_ai_models</code>.</li>
  <li><strong>Self-Learning Quality Ranking:</strong> Combines curated family strength scores with real latency and success-rate feedback.</li>
  <li><strong>Granular Cooldown Isolation:</strong> Separates per-key, per-model, and per-(model, key) cooldowns in Redis/cache with automatic exponential backoff and multi-key round-robin rotation.</li>
  <li><strong>Reasoning-Model Headroom:</strong> Automatically allocates sufficient completion token budgets for reasoning models (<code>gpt-oss-120b</code>, <code>qwen3</code>, <code>nemotron</code>, <code>gemini-2.5/3.x</code>) and strips internal <code>&lt;think&gt;</code> traces cleanly during SSE streaming.</li>
</ul>

<hr />

<h2>📦 Repository Layout</h2>

<table>
  <thead>
    <tr>
      <th>Path</th>
      <th>Description</th>
    </tr>
  </thead>
  <tbody>
    <tr>
      <td><code>Back-End/</code></td>
      <td>Django 5.2 LTS API, Flow Engine, Multi-AI Router, Knowledge BM25 RAG, Billing/Wallet, Channels, Academy &amp; Staff APIs</td>
    </tr>
    <tr>
      <td><code>Front-End/</code></td>
      <td>React 18 + TypeScript + Vite + Tailwind CSS + React Flow Builder + Recharts + Zustand + Vitest</td>
    </tr>
    <tr>
      <td><code>scripts/dev.ps1</code></td>
      <td>Unified local Windows stack launcher (Django + Vite + Scheduler + Telegram Poller + Wallet Bot)</td>
    </tr>
    <tr>
      <td><code>fuull_deploy.py</code></td>
      <td>Automated Git push &amp; zero-conflict SSH/Docker/Nginx/HTTPS deployment pipeline for Ubuntu VPS</td>
    </tr>
  </tbody>
</table>

<hr />

<h2 id="-quick-start-local">🚀 Quick Start (Local Development)</h2>

<h3>1. Backend (Django)</h3>

```powershell
cd Back-End
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

<ul>
  <li>Swagger OpenAPI UI: <code>http://localhost:8000/api/docs/</code></li>
  <li>Run local Telegram bot polling (no HTTPS tunnel required): <code>python manage.py run_telegram_bots</code></li>
</ul>

<h3>2. Frontend (React + Vite)</h3>

```powershell
cd Front-End
npm install
npm run dev
```

<p>Open <code>http://localhost:5173</code> — or launch the complete Windows stack in one command with <code>.\scripts\dev.ps1</code>.</p>

<hr />

<h2 id="-one-command-production-deploy">🛰️ One-Command Production Deploy</h2>

<p>BotDelus ships with <a href="fuull_deploy.py"><code>fuull_deploy.py</code></a> — a zero-conflict deployment orchestrator designed for shared VPS environments:</p>

<ol>
  <li>Runs local pre-flight security checks to ensure <code>.env</code> and credentials are never committed to Git.</li>
  <li>Commits and pushes code cleanly to <code>https://github.com/Kabir0067/BotDelus.git</code>.</li>
  <li>Connects over SSH, installs missing dependencies (Git, Docker, Compose, Nginx, Certbot), clones/updates into an isolated directory, and provisions production <code>.env</code> secrets without touching other projects on the server.</li>
  <li>Builds and starts the stack on isolated loopback ports (supporting both <strong>SQLite WAL + automated hot backups</strong> and <strong>PostgreSQL 17</strong>).</li>
  <li>Configures an isolated Nginx virtual host for <code>bot.delus.tech</code>, issues Let's Encrypt TLS certificates, registers Telegram webhooks, and verifies live health.</li>
</ol>

```bash
python fuull_deploy.py --check-only   # Verify local setup & config
python fuull_deploy.py                # Commit, push & deploy to production (SQLite default)
python fuull_deploy.py --db postgres  # Deploy with PostgreSQL 17 backend
```

<hr />

<h2>🧪 Quality &amp; Verification</h2>

<ul>
  <li><strong>Backend API &amp; Contract Suite:</strong> <code>python manage.py test tests</code> (including OpenAPI Swagger sweep across all endpoints)</li>
  <li><strong>Schema &amp; Migration Integrity:</strong> <code>python manage.py check</code> &bull; <code>makemigrations --check</code> &bull; <code>spectacular --validate --fail-on-warn</code></li>
  <li><strong>Frontend Parity &amp; UI Tests:</strong> <code>npm run typecheck</code> &bull; <code>npm run check:i18n</code> (900+ keys verified across EN / RU / TG) &bull; <code>npm test</code> (Vitest) &bull; <code>npm run build</code></li>
</ul>

<div align="center">
  <br />
  <sub>Built with craft for creators, startups &amp; automation teams · <strong>BotDelus</strong></sub>
</div>
