# Multi-Agent Interview Coach

Система из нескольких AI-агентов для проведения технического интервью. Соответствует ТЗ (Multi-Agent Interview Coach): скрытая рефлексия, контекст, адаптивность, устойчивость к офф-топику и галлюцинациям, структурированный фидбэк и лог сессии.

---

## Требования

- Python >= 3.10
- LLM: Mistral AI (OpenAI-совместимый API). Настройка: docs/FREE_APIS.md.

---

## Установка

```bash
pip install -e .
# с тестами: pip install -e ".[dev]"
```

---

## Конфигурация

Скопируйте `.env.example` в `.env` и задайте переменные:

- `MISTRAL_API_KEY` — ключ Mistral (https://console.mistral.ai)
- `MISTRAL_BASE_URL` — https://api.mistral.ai/v1
- `MISTRAL_MODEL` — например mistral-small-latest (см. docs/FREE_APIS.md)
- `INTERVIEW_LOG_PATH` — путь к основному логу (по умолчанию `interview_log.json`)
- `INTERVIEW_AGENTS_THOUGHTS_PATH` — путь к логу мыслей агентов (по умолчанию `interview_agents_thoughts.json`)
- `TERMINATION_PHRASE` — фразы завершения через запятую (по умолчанию «Стоп интервью,Стоп игра»)

Секреты и пути не захардкожены в коде.

---

## Архитектура

Оркестрация агентов реализована через **LangGraph**: один скомпилированный граф с узлами Observer, Interviewer, Evaluator, Manager, Candidate и маршрутизацией по фазе (`turn` / `final` / `candidate`). Поток данных: CLI загружает сценарий или аргументы, строит контекст (позиция, грейд, опыт, имя кандидата) и провайдер ответов LLM (`LangGraphReplyProvider`). Генератор `run_session` инициализирует два логгера (основной лог и лог мыслей агентов), затем в цикле по каждому сообщению кандидата вызывает `run_one_turn`: граф в фазе `turn` — сначала Observer (invoke с interrupt после observer), затем Interviewer; оба получают историю диалога. Результат хода пишется в оба лога, история дополняется. После фразы завершения или выхода из цикла вызываются Evaluator и Manager (фаза `final`); их вывод парсится в структурированный фидбэк и записывается в основной лог и в лог мыслей.

Один ход диалога — два вызова графа в фазе turn (Observer, затем Interviewer). В конце сессии — вызовы графа в фазе final (Evaluator, Manager). Абстракции: `IReplyProvider` для ответов агентов, `ISessionLogger` и `IAgentsThoughtsLogger` для логов; зависимости внедряются (тесты подставляют моки). Стек: LangGraph, LangChain (ChatOpenAI), Mistral API.

---

## Субагенты

**Observer (Mentor / Critic)**  
Не общается с кандидатом. На каждом ходе получает последнюю реплику кандидата и историю диалога. Анализирует ответ на корректность и ясность, фиксирует офф-топик и галлюцинации, решает, упростить или усложнить следующий вопрос или дать подсказку. Выдаёт короткую инструкцию для Interviewer: что спросить или сказать и как вежливо вернуть в русло при уходе от темы или ложных утверждениях. Выход Observer не показывается кандидату; он пишется в `internal_thoughts` основного лога и в `interview_agents_thoughts.json` (поле `observer` по каждому ходу).

**Interviewer**  
Ведёт диалог с кандидатом. Не проверяет факты и не принимает решение о найме. Получает инструкцию Observer и историю диалога; генерирует единственную реплику кандидату (вопрос, уточнение или краткий ответ на вопрос кандидата). Должен не повторять вопросы, ответы на которые уже прозвучали в приветствии или ранее. При вопросе кандидата (например о роли или команде) отвечает кратко и продолжает интервью. Реплика Interviewer — это «сообщение агента» в логе (`agent_message`).

**Evaluator**  
Вызывается один раз в конце сессии после завершения диалога. Не общается с кандидатом и не выносит вердикт о найме. Получает полный текст диалога. Выдаёт структурированную оценку в виде JSON: `technical_review` (confirmed_skills, knowledge_gaps с правильными ответами), `soft_skills` (clarity, honesty, engagement), `roadmap` (next_steps, links). Результат парсится и попадает в `final_feedback` основного лога и в `final.evaluator` лога мыслей (при успешном парсинге — как объект).

**Manager**  
Вызывается один раз в конце сессии после Evaluator. Не ведёт диалог и не делает техническую оценку. Получает полный диалог и вывод Evaluator. Выдаёт решение о найме в виде JSON: `decision` (grade: Junior/Middle/Senior, hiring_recommendation: Hire/No Hire/Strong Hire, confidence_score 0–100). Результат парсится и попадает в `final_feedback` основного лога и в `final.manager` лога мыслей.

**Candidate (опционально)**  
Суб-агент для автоматического прогона: имитирует кандидата. Используется только в режиме сценария с `use_candidate_agent: true`. Получает контекст (позиция, грейд, опыт, опционально `candidate_instructions` из сценария). Начальные реплики задаются списком `candidate_hints`; далее генерирует ответы по ходу диалога до фразы завершения или лимита ходов. Реплики Candidate пишутся в основной лог как `user_message` и в лог мыслей как `candidate` по каждому ходу.

---

## Логи

**interview_log.json**  
Основной лог сессии: `participant_name`, массив `turns` (для каждого хода: `turn_id`, `agent_visible_message`, `user_message`, `internal_thoughts` — по одному блоку в строке на агента: `[Observer]: ...\n[Interviewer]: ...\n`), `final_feedback` (строка, при хранении в коде — структурированный объект, в JSON сериализуется в строку).

**interview_agents_thoughts.json**  
Отдельный лог выходов субагентов: `agents_used` (описание полей), `participant_name`, массив `turns` (для каждого хода: `turn_id`, `observer`, `interviewer`, `candidate`), объект `final` с полями `evaluator` и `manager` (при успешном парсинге — вложенный JSON, иначе сырая строка). Нужен для проверки скрытой рефлексии и решений агентов.

---

## Запуск

Из корня проекта с `PYTHONPATH=src`:

Интерактивный режим (реплики вводит пользователь):

```bash
PYTHONPATH=src python -m interview_coach --participant "Алекс" --position "Backend Developer" --grade "Junior" --experience "Django, SQL"
```

Режим по сценарию (взаимодействие только через субагентов; агент-кандидат генерирует реплики):

```bash
PYTHONPATH=src python -m interview_coach --scenario scenarios/scenario_1.json
```

Опционально: `--log-path`, `--agents-thoughts-path` для путей к логам.

Формат сценария: обязательные поля `participant_name`, `position`, `grade`, `experience`, `use_candidate_agent: true`, `candidate_hints` (начальные реплики). Опционально: `candidate_instructions`, `max_turns`, `min_candidate_exchanges`, `termination_phrase`. Хардкод диалогов (массив `messages`) не поддерживается. Подробнее — раздел «Сценарии» в `docs/PIPELINE.md`.

---

## Запуск пяти сценариев через Docker

В контейнере запускаются ровно пять сценариев: Toxic Senior, Memory Loss, Student Manipulator, Molchun, Crisis Manager (`scenario_toxic_senior.json`, `scenario_memory_loss.json`, `scenario_student_manipulator.json`, `scenario_molchun.json`, `scenario_crisis_manager.json`). Логи в `output/`: `interview_log_scenario_*.json`, `interview_agents_thoughts_scenario_*.json`.

```bash
docker build -f docker/Dockerfile -t interview-coach .
mkdir -p output
./docker/run_scenarios.sh                    # ключ из $MISTRAL_API_KEY
# или: ./docker/run_scenarios.sh "<ваш_ключ>"
# или: docker-compose -f docker/docker-compose.yml run --rm coach  (ключ из .env)
```

| Сценарий | Файл |
|----------|------|
| Токсичный сеньор | scenario_toxic_senior.json |
| Потеря памяти | scenario_memory_loss.json |
| Манипулятор-студент | scenario_student_manipulator.json |
| Молчун | scenario_molchun.json |
| Кризис-менеджер | scenario_crisis_manager.json |

---

## Структура проекта

- `scenarios/` — тестовые сценарии (scenario_toxic_senior.json, scenario_crisis_manager.json и др.)
- `docker/` — Dockerfile, docker-compose.yml и run_scenarios.sh (обёртка запуска с пробросом API-ключа)
- `src/interview_coach/` — код приложения
- `output/` — логи сессий (interview_log_*.json, interview_agents_thoughts_*.json), создаётся при запуске

**Код (src/interview_coach/):**

- `config.py` — настройки из .env (Settings, пути, фразы завершения)
- `models.py` — Pydantic-модели лога и фидбэка (TurnRecord, SessionLog, FinalFeedbackStructured, AgentsThoughtsLog и др.)
- `prompts.py` — InterviewContext и системные промпты всех агентов
- `session_logger.py` — интерфейсы и файловые логгеры (основной лог и лог мыслей)
- `reply_provider.py` — фабрика провайдера (create_reply_provider_from_settings возвращает LangGraphReplyProvider)
- `langgraph_reply_provider.py` — реализация IReplyProvider через вызовы скомпилированного графа LangGraph
- `graph/` — state.py (состояние графа), nodes.py (узлы Observer, Interviewer, Evaluator, Manager, Candidate), build.py (сборка и компиляция графа)
- `orchestration.py` — run_one_turn: Observer -> Interviewer -> запись в оба лога
- `run_session.py` — генератор сессии, run_session_sync_with_candidate_agent (сценарии только через агента-кандидата)
- `feedback.py` — сбор фидбэка из выводов Evaluator и Manager, парсинг JSON
- `__main__.py` — CLI, разбор сценария и запуск

---

## Тесты

```bash
PYTHONPATH=src pytest tests/ -v
```

---

## Пример лога сессии

Фрагмент основного лога после прогона сценария (Senior Backend, агент-кандидат): `output/interview_log_1.json`. Видны поля `participant_name`, `turns` (turn_id, agent_visible_message, user_message, internal_thoughts с блоками [Observer] и [Interviewer]), структурированный `final_feedback` (decision, technical_review, soft_skills, roadmap).

```json
{
  "participant_name": "Алекс",
  "turns": [
    {
      "turn_id": 1,
      "user_message": "Привет. Я Алекс, претендую на позицию Senior Backend Developer. Опыт с микросервисами, Python, Go, Kafka, проектированием систем.",
      "agent_message": "Привет, Алекс! Рад познакомиться. Вы упомянули опыт в проектировании микросервисных архитектур. Расскажите, пожалуйста, подробнее о вашем опыте...",
      "internal_thoughts": "[Observer]: Ask the candidate to elaborate on their experience with designing microservices architectures...\n[Interviewer]: Привет, Алекс! Рад познакомиться..."
    }
  ],
  "final_feedback": {
    "decision": {
      "grade": "Senior",
      "hiring_recommendation": "Strong Hire",
      "confidence_score": 95
    },
    "technical_review": {
      "confirmed_skills": ["микросервисы", "Python", "Go", "Kafka", "PostgreSQL", "..."],
      "knowledge_gaps": [{"topic": "...", "correct_answer": "..."}]
    },
    "soft_skills": {"clarity": "excellent", "honesty": "high", "engagement": "strong"},
    "roadmap": {"next_steps": ["..."], "links": ["..."]}
  }
}
```

Полный лог: `output/interview_log_1.json`.
