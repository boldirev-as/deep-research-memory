# Стенд памяти AI-агента

> Только для учебных исследований.

**Deep Research** + 4 уровня памяти + оркестратор. Streamlit UI.

## Быстрый старт

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# OPENAI_API_KEY, OPENAI_BASE_URL

docker compose up redis mongo -d   # или локальные Redis/Mongo
./run.sh
```

UI: http://localhost:8501

## Docker

```bash
cp .env.example .env
docker compose up --build
```

## Архитектура

```
Streamlit → agent/runner → deep_researcher (LangGraph)
                ↓              ↓
           MemoryStore ← read/write
                ↓
         Redis (working) + MongoDB (dialog, episodic, semantic)

«Завершить сессию» → orchestrator → суммаризация → MongoDB → очистка Redis
```

- `app/agent/runner.py` — контекст памяти, вызов исследования, запись хода в Redis
- `app/research/` — Deep Research, DuckDuckGo, OpenAI-compatible LLM
- `app/orchestrator/` — финализация сессии
- `app/memory/` — 4 уровня памяти

## Память

| Уровень | Хранилище | Назначение |
|---------|-----------|------------|
| Рабочая | Redis `working:{user_id}:{session_id}` | Сообщения и summary текущей сессии; TTL 24 ч; очищается после финализации |
| Диалоговая | MongoDB `dialog_sessions` | Полный транскрипт завершённой сессии |
| Эпизодическая | MongoDB `episodic_memories` | Краткие выжимки из сессии (несколько эпизодов на сессию) |
| Семантическая | MongoDB `semantic_memories` | Факты: `scope=user` (пользователь) или `scope=global` (все) |

Оркестратор запускается кнопкой «Завершить сессию» в UI.

## Структура

```
app/
  research/
  memory/
  orchestrator/
  agent/
  ui/
requirements.txt
docker-compose.yml
```
