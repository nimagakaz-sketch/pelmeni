# Аэрогриль Меню — Telegram Bot + Mini App

Полноценное приложение для Telegram: ежедневный автоматический парсинг рецептов для аэрогриля, расчёт КБЖУ, сравнение цен в торговых сетях **Магнит**, **Пятёрочка** и **Лента**, и интерфейс Telegram Mini App с панелью **Liquid Glass**.

## Стек
- **Frontend (TMA):** React 18, Vite, TypeScript, Tailwind CSS v4, `@telegram-apps/sdk-react`, `telegram-web-app.js`, Liquid Glass Tab Bar.
- **Backend:** Python 3.12, FastAPI, Aiogram 3.x, SQLAlchemy 2.0 (async), Alembic, APScheduler.
- **Парсинг и обработка:** `httpx`, `BeautifulSoup4`, `lxml`, `Pillow`, встроенный справочник нутриентов + опциональный LLM API (`LLM_API_KEY`).
- **БД и инфраструктура:** PostgreSQL 16 (или SQLite для локального MVP), Redis 7, Docker Compose, Nginx.

## Структура проекта
```
pelmeni/
├── backend/
│   ├── alembic/              # Миграции БД
│   ├── app/
│   │   ├── api/              # FastAPI эндпоинты и верификация Telegram initData
│   │   ├── bot/              # Aiogram 3.x бот (/start, /menu, /settings, рассылка)
│   │   ├── core/             # Настройки и подключение к БД
│   │   ├── models/           # Recipe, Ingredient, RecipeIngredient, StorePrice, DailyMenu, User, UserFavorite, ShoppingListItem
│   │   ├── schemas/          # Pydantic-схемы API
│   │   └── services/
│   │       ├── nutrition/    # Нормализация граммовок и расчёт КБЖУ
│   │       ├── pricing/      # PriceAggregatorService (Магнит, Пятёрочка, Лента + fallback)
│   │       ├── scraper/      # RecipeScraperService (1000.menu, povarenok.ru, russianfood.com, edimdoma.ru)
│   │       └── scheduler.py  # APScheduler (00:00 МСК парсинг, 08:30 МСК рассылка)
│   └── requirements.txt
├── frontend/                 # React + Vite + Liquid Glass TMA
├── docker-compose.yml
└── .env.example
```

## Быстрый локальный запуск (без Docker)

### 1. Backend
```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp ../.env.example .env
# Впишите BOT_TOKEN и WEBAPP_URL в .env
uvicorn app.main:app --reload --port 8000
```
По умолчанию в `.env.example` используется SQLite (`sqlite+aiosqlite:///./airfryer.db`), поэтому сервер запускается сразу без установки PostgreSQL.

### 2. Frontend (Telegram Mini App)
```bash
cd frontend
npm install
npm run dev
```
Фронтенд поднимется на `http://localhost:5173` и проксирует `/api` и `/media` на `http://localhost:8000`.

## Запуск в Docker (Production)
```bash
cp .env.example .env
# Задайте BOT_TOKEN, WEBAPP_URL=https://your-domain.example, CORS_ORIGINS
docker compose up -d --build
```

### Примечание по HTTPS для Telegram Mini App
Telegram требует `https://` для `WebAppInfo` и `MenuButtonWebApp`. На сервере рекомендуется поставить Caddy или Nginx + Certbot перед портом `5173` (или `80/443`).
