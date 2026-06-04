# Deep Research Memory UI

Небольшой стенд для исследовательского агента с памятью. Я собирал его как учебный проект: хотелось не просто отправлять запрос в LLM, а посмотреть, как можно хранить контекст между запусками и потом использовать его в следующих ответах.

Внутри есть Streamlit-интерфейс, Redis для рабочей памяти текущей сессии, MongoDB для более долгой памяти и подключение к OpenAI-compatible API, например OpenRouter.

## Что умеет

- запускать исследовательский запрос из веб-интерфейса;
- сохранять пару `вопрос -> ответ` в рабочую память;
- показывать последние сообщения из Redis прямо в UI;
- финализировать сессию через оркестратор памяти;
- работать с OpenRouter или другим OpenAI-compatible endpoint;
- запускаться на сервере через `systemd`;
- нормально переживать rerun Streamlit без белого экрана.

## Как устроено

Основные части проекта:

- `app/ui/app.py` — Streamlit-интерфейс;
- `scripts/streamlit_app.py` — стабильная точка входа для Streamlit;
- `app/memory/` — работа с Redis и MongoDB;
- `app/orchestrator/` — финализация сессии и извлечение фактов;
- `app/agent/` и `app/research/` — исходный более тяжёлый LangGraph research-flow.

В UI сейчас используется более быстрый путь через OpenAI-compatible модель. Полный LangGraph-flow оставлен в коде, но для маленького VPS он оказался тяжёлым: может долго выполняться и подвешивать пользовательский сценарий.

## Требования

- Python 3.12+
- Redis
- MongoDB
- API-ключ OpenRouter или другого OpenAI-compatible провайдера

## Быстрый запуск

Сначала ставим зависимости:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

Потом в `.env` нужно прописать ключ:

```env
OPENAI_API_KEY=your-api-key
OPENAI_BASE_URL=https://openrouter.ai/api/v1
```

Для OpenRouter модель можно оставить такой:

```env
FINAL_REPORT_MODEL=openai:openai/gpt-5-mini
```

Redis и MongoDB должны быть запущены локально. После этого стартуем UI:

```bash
streamlit run scripts/streamlit_app.py \
  --server.address=0.0.0.0 \
  --server.port=8501 \
  --server.headless=true
```

Открыть в браузере:

```text
http://localhost:8501
```

## Запуск на сервере

Пример `systemd`-сервиса:

```ini
[Unit]
Description=Deep Research Memory Streamlit App
After=network.target redis-server.service mongod.service
Wants=redis-server.service mongod.service

[Service]
Type=simple
WorkingDirectory=/opt/deep-research-memory
EnvironmentFile=-/opt/deep-research-memory/.env
Environment=PYTHONUNBUFFERED=1
ExecStart=/opt/deep-research-memory/.venv/bin/python -m streamlit run scripts/streamlit_app.py --server.address=0.0.0.0 --server.port=8501 --server.headless=true --browser.gatherUsageStats=false
Restart=always
RestartSec=5
User=root
Group=root

[Install]
WantedBy=multi-user.target
```

Если приложение нужно открыть не в корне, а, например, по `/research`, то к запуску Streamlit надо добавить:

```bash
--server.baseUrlPath=research
```

А в reverse proxy прокинуть `/research*` на `127.0.0.1:8501`.

## Переменные окружения

Главные настройки лежат в `.env`:

- `OPENAI_API_KEY` — ключ провайдера;
- `OPENAI_BASE_URL` — OpenAI-compatible endpoint;
- `FINAL_REPORT_MODEL` — модель для быстрого UI-ответа;
- `RESEARCH_MODEL`, `SUMMARIZATION_MODEL`, `COMPRESSION_MODEL` — модели для полного research-flow;
- `*_MODEL_MAX_TOKENS` — лимиты токенов;
- `REDIS_URL` — адрес Redis;
- `MONGO_URI` и `MONGO_DB` — настройки MongoDB.

Реальный `.env` нельзя коммитить. В репозитории лежит только `.env.example`.

## Что я поменял относительно исходной идеи

Изначально проект был ближе к полноценному Deep Research через LangGraph. На практике на маленьком VPS это вело себя нестабильно: долгий graph-run мог подвесить Streamlit-сессию, а после rerun иногда появлялся белый экран.

Поэтому я сделал несколько практичных правок:

- добавил `scripts/streamlit_app.py`, который заново исполняет UI-файл на каждом rerun;
- вынес запуск исследования в фоновую задачу;
- сделал быстрый OpenAI-compatible путь для кнопки в UI;
- оставил запись ответа в Redis-память;
- добавил настройки лимитов токенов через `.env`.

Это не “идеальный production research agent”, а понятный рабочий стенд, который можно запускать, ломать, изучать и постепенно улучшать.

## Проверка

Минимальная ручная проверка:

1. Открыть UI.
2. Ввести короткий запрос.
3. Нажать `Запустить исследование`.
4. Дождаться сообщения `Исследование завершено`.
5. Проверить, что в блоке `Рабочая память` стало `Сообщений: 2`.

Если модель не отвечает, сначала стоит проверить `.env`: ключ, `OPENAI_BASE_URL`, название модели и лимиты токенов.
