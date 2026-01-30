# Пайплайн обработки диалога Interview Coach

Подробное пошаговое описание того, как обрабатывается один диалог (режим сценария или интерактивный).

---

## Общая схема

Оркестрация реализована через **LangGraph**: один скомпилированный граф с узлами Observer, Interviewer, Evaluator, Manager, Candidate и маршрутизацией по фазе (`turn` / `final` / `candidate`) и флагам (`skip_observer`, `skip_evaluator`). Четыре агента интервью: **Observer**, **Interviewer** (по ходам диалога), **Evaluator** и **Manager** (в конце сессии). Для автоматических тестов доступен суб-агент **Candidate (соискатель)**: он генерирует реплики кандидата по подсказкам (hints) или по инструкции LLM.

```
CLI (__main__.py)
    -> Загрузка конфига и сценария/аргументов
    -> Создание InterviewContext и ReplyProvider
    -> run_session_sync_with_candidate_agent() (сценарий) или run_session() (генератор, интерактив)
        -> Инициализация логгеров (interview_log.json, interview_agents_thoughts.json)
        -> Цикл по сообщениям пользователя:
            -> run_one_turn()
                -> LLM: Observer (инструкция для Interviewer)
                -> LLM: Interviewer (ответ кандидату)
                -> Запись хода в оба лога
        -> Финал: LLM Evaluator (technical_review, soft_skills, roadmap), LLM Manager (decision)
        -> Сборка фидбэка из JSON, запись final.evaluator / final.manager в thoughts log, сохранение логов
```

---

## Шаг 1. Точка входа (CLI)

**Файл:** `src/interview_coach/__main__.py`

1. Парсятся аргументы: `--participant`, `--position`, `--grade`, `--experience`, `--scenario`, `--log-path`, `--agents-thoughts-path`.
2. Загружаются настройки из окружения: `get_settings()` читает `.env` (путь к `.env` задаётся в `config.py` относительно корня проекта).
3. Проверяется наличие Mistral API ключа (`MISTRAL_API_KEY`); при пустом ключе выход с ошибкой.
4. **Режим сценария** (`--scenario scenarios/scenario_1.json` или другой путь):
   - Сценарий обязан содержать `use_candidate_agent: true`. Взаимодействие только через субагентов; хардкод диалогов (массив `messages`) не поддерживается.
   - Читается JSON: `participant_name`, `position`, `grade`, `experience`, `candidate_hints` (начальные реплики агента-соискателя), при необходимости `candidate_instructions`.
   - Вызывается `run_session_sync_with_candidate_agent`: начальные реплики из `candidate_hints`; дальше кандидат генерирует ответы через `get_candidate_reply(..., hint=None)` до фразы завершения или `max_turns`.
   - **Параметры управления**: в сценарии — `max_turns`, `termination_phrase`, `min_candidate_exchanges`; в `.env` — `INTERVIEW_MAX_TURNS`, `TERMINATION_PHRASE`.
   - Пути логов: `args.log_path` или `settings.interview_log_path`, `args.agents_thoughts_path` или `settings.agents_thoughts_path`.
5. **Режим интерактивный** (без `--scenario`): параметры из аргументов или переменных окружения, значения по умолчанию (например, "Candidate", "Backend Developer", "Junior").

---

## Шаг 2. Контекст и провайдер ответов

**Файлы:** `config.py`, `prompts.py`, `llm_config.py`, `reply_provider.py`

1. Создаётся **InterviewContext** (dataclass): `position`, `grade`, `experience`, `participant_name`. Используется в системных промптах и нигде не захардкожен.
2. Строятся системные промпты для четырёх агентов:
   - **Observer:** наблюдатель/критик; анализировать ответ кандидата, проверять на факты, предлагать следующий шаг для Interviewer; выводить только инструкцию в 1–3 предложения.
   - **Interviewer:** интервьюер; не проверять факты и не решать hire/no hire; следовать инструкции Observer; отвечать только текстом для кандидата.
   - **Evaluator:** анализирует полный диалог; выдаёт JSON: technical_review, soft_skills, roadmap; не принимает решение о найме.
   - **Manager:** принимает решение о найме; выдаёт JSON: decision (grade, hiring_recommendation, confidence_score); не делает техническую оценку.
3. **create_reply_provider_from_settings(settings, context):**
   - Из `settings` создаётся LangChain `ChatOpenAI` (api_key, base_url, model — Mistral, переменные `MISTRAL_*` в `.env`).
   - Собирается граф LangGraph (`compile_interview_graph`) с узлами observer, interviewer, evaluator, manager, candidate и компиляцией с `interrupt_after=["observer"]` для получения инструкции Observer за один вызов.
   - Возвращается `LangGraphReplyProvider` (реализация `IReplyProvider`), который при каждом методе вызывает граф с нужным состоянием (phase, skip_observer, skip_evaluator и т.д.).

---

## Шаг 3. Запуск сессии

**Файл:** `src/interview_coach/run_session.py`

В режиме сценария вызывается **run_session_sync_with_candidate_agent**: внутри создаётся генератор **run_session(...)** с параметрами участник, должность, грейд, опыт, пути логов, `reply_provider`. Начальные реплики кандидата берутся из `candidate_hints`; далее реплики генерирует субагент Candidate (`get_candidate_reply(..., hint=None)`). В интерактиве реплики вводит пользователь.

1. **Инициализация** (внутри run_session):
   - Создаётся **FileSessionLogger(log_path)** и **FileAgentsThoughtsLogger(thoughts_path)**.
   - Вызываются `logger.start_session(participant_name)` и `thoughts_logger.start_session(participant_name)`.
   - Функция завершения: `default_termination_check(phrase, msg)`.
   - `chat_history` — список сообщений для контекста LLM.
2. **next(gen)** — доводит генератор до первого `yield` (ожидание первого сообщения).

---

## Шаг 4. Цикл по сообщениям пользователя (один ход = run_one_turn)

**Файлы:** `run_session.py`, `orchestration.py`, `reply_provider.py`

Для каждого `user_message`: в сценарии он приходит из `candidate_hints` или от агента-кандидата; в интерактиве — ввод с клавиатуры.

1. **gen.send(user_message)** передаёт сообщение в генератор.
2. Внутри генератора вызывается **run_one_turn(...)**.

### 4.1. Вызов Observer (первый запрос к LLM)

**reply_provider.get_observer_instruction(user_message, chat_history):**

1. История диалога форматируется в строку: `"user: ...\nassistant: ..."` или `"(no prior messages)"`.
2. Формируется пользовательский контент для LLM:
   - "Conversation so far: ..."
   - "Candidate just said: {user_message}"
   - "Provide a short instruction for the Interviewer (1-3 sentences): what to ask or say next, and how to redirect if off-topic or hallucination."
3. Один вызов **chat.completions.create**: `system` = системный промпт Observer, `user` = этот контент. Модель и клиент из настроек.
4. Ответ LLM возвращается как **observer_raw** (инструкция для Interviewer).

### 4.2. Нормализация текста Observer

**orchestration._normalize_observer_text(observer_raw):** убирается лишний префикс `[Observer]:` в начале, если он есть; результат — **observer_text**.

### 4.3. Вызов Interviewer (второй запрос к LLM)

**reply_provider.get_interviewer_reply(user_message, observer_raw, chat_history):**

1. Та же история диалога форматируется в строку.
2. Пользовательский контент:
   - "Conversation so far: ..."
   - "Candidate just said: {user_message}"
   - "Observer instruction: {observer_raw}"
   - "Generate your reply to the candidate (only the message to the candidate, no meta-commentary)."
3. Второй вызов **chat.completions.create**: `system` = системный промпт Interviewer, `user` = этот контент.
4. Ответ LLM — **agent_message** (то, что «интервьюер» говорит кандидату).

### 4.4. Формирование internal_thoughts и запись в логи

1. **internal_thoughts** для основного лога: строка вида  
   `"[Observer]: {observer_text} [Interviewer]: {interviewer_text}"`.  
   interviewer_text — краткий ответ Interviewer (до 400 символов); в логе мыслей по каждому ходу также пишутся Observer, Interviewer, Candidate.
2. **logger.append_turn(turn_id, user_message, agent_message, internal_thoughts):**
   - В `SessionLog` добавляется `TurnRecord`: номер хода, реплика пользователя, ответ агента, internal_thoughts.
3. **thoughts_logger.append_turn(turn_id, observer_text, interviewer_text, candidate_thought=user_message):**
   - В `AgentsThoughtsLog` добавляется `AgentThoughtsTurn`: turn_id, Observer, Interviewer (краткий ответ), Candidate (реплика кандидата за ход).
4. **thoughts_logger.flush()** — содержимое `AgentsThoughtsLog` записывается в `interview_agents_thoughts.json`.
5. В генераторе: `chat_history` дополняется парой (user_message, agent_message).
6. Проверка завершения: **is_termination_phrase(user_message)** — если true, после этого хода сессия завершится.
7. **yield agent_message** — вызывающему коду возвращается ответ интервьюера (в сценарии он не выводится в консоль; в интерактиве выводится «Interviewer: ...»).

### 4.5. После каждого сообщения

- Вызывается **next(gen)**. При StopIteration возвращается итоговый `SessionLog`.
- При пустом сообщении или `gen.send(None)` генератор выходит из цикла ходов.

---

## Шаг 5. Завершение сессии (Evaluator и Manager)

**Файл:** `run_session.py`, `feedback.py`, `reply_provider.py`

1. Когда цикл по ходам завершён (лимит ходов или фраза завершения):
   - Берётся текущий **session_log** из `logger.get_log()`.
   - **format_dialogue_from_log(session_log)** — диалог форматируется в текст (Turn 1, user: ..., assistant: ..., Turn 2, ...).
   - **reply_provider.get_evaluator_feedback(dialogue_text)** — один вызов LLM (Evaluator): системный промпт Evaluator, пользовательский контент = полный диалог. Ответ — сырой текст/JSON (technical_review, soft_skills, roadmap).
   - **reply_provider.get_manager_decision(dialogue_text, evaluator_raw)** — один вызов LLM (Manager): системный промпт Manager, пользовательский контент = диалог + вывод Evaluator. Ответ — сырой текст/JSON (decision: grade, hiring_recommendation, confidence_score).
   - **build_final_feedback_from_agents(reply_provider, session_log, participant_name)** внутри уже вызвала Evaluator и Manager; парсит JSON из обоих ответов и собирает **FinalFeedbackStructured**. При ошибке парсинга подставляются значения по умолчанию (placeholder).
   - **logger.set_final_feedback(final_feedback_to_log_value(feedback))** — в `SessionLog` записывается `final_feedback` (dict), затем **flush()** — весь `SessionLog` пишется в `interview_log.json`.
   - **thoughts_logger.set_final_thoughts(evaluator_raw, manager_raw)** — в `AgentsThoughtsLog` записывается объект `final` с полями `evaluator` и `manager` (сырые выводы LLM).
   - **thoughts_logger.flush()** — `AgentsThoughtsLog` пишется в `interview_agents_thoughts.json`.
2. **return logger.get_log()** — генератор возвращает итоговый `SessionLog` (при StopIteration значение доступно как `e.value`).

---

## Шаг 6. Итог в CLI

**Файл:** `__main__.py`

1. В режиме сценария: если `run_session_sync_with_candidate_agent` вернул `None`, код выходит с кодом 1; иначе выводит «Log saved to ...», «Agents thoughts saved to ...» и выходит с кодом 0.
2. В интерактивном режиме: после StopIteration или Ctrl+C выводится сообщение о завершении и путь к логу.

---

## Потоки данных

| Данные | Откуда | Куда |
|--------|--------|------|
| Конфиг (API key, base_url, model) | `.env` -> `Settings` | LangGraphReplyProvider, ChatOpenAI |
| Контекст (position, grade, experience, participant_name) | Сценарий / CLI | Системные промпты, логи |
| Реплики пользователя | Сценарий: агент-кандидат (candidate_hints + get_candidate_reply) или интерактив: input() | run_one_turn, chat_history |
| Инструкция Observer | LLM (1-й вызов) | Ввод для Interviewer, internal_thoughts, interview_agents_thoughts.json |
| Ответ кандидату | LLM (2-й вызов) | chat_history, interview_log.json (agent_message), вывод в интерактиве |
| Основной лог | SessionLog (TurnRecord + final_feedback) | interview_log.json |
| Размышления суб-агентов | AgentsThoughtsLog (turns: Observer/Interviewer/Candidate; final: evaluator, manager) | interview_agents_thoughts.json |
| Вывод Evaluator | LLM (вызов в конце сессии) | final_feedback (technical_review, soft_skills, roadmap), interview_agents_thoughts.json |
| Вывод Manager | LLM (вызов в конце сессии) | final_feedback (decision), interview_agents_thoughts.json |

---

## Параметры управления моделированием

Чтобы приближённо контролировать процесс моделирования (режим сценария и агент-соискатель):

| Параметр | Где задать | Описание |
|----------|------------|----------|
| **max_turns** | Сценарий JSON | Максимум ходов диалога (по умолчанию из .env INTERVIEW_MAX_TURNS). |
| **INTERVIEW_MAX_TURNS** | `.env` | Глобальный лимит ходов (1–200), используется, если в сценарии нет `max_turns`. |
| **termination_phrase** | Сценарий JSON или `.env` TERMINATION_PHRASE | Фразы завершения (через запятую); при совпадении с репликой кандидата сессия заканчивается и выдаётся фидбэк. |
| **min_candidate_exchanges** | Сценарий JSON | Минимум обменов, после которых соискатель может попросить фидбэк (по умолчанию 5); попадает в промпт агента-соискателя. |
| **candidate_hints** | Сценарий JSON | Только начальные реплики (например интро); дальше соискатель генерирует ответы сам. |
| **use_literal_hints** | Сценарий JSON | `true` — начальные реплики из `candidate_hints` подставляются как есть; `false` — генерируются LLM по подсказкам. |

Пример в сценарии: `max_turns: 30`, `min_candidate_exchanges: 5`, `termination_phrase: "Стоп интервью,Стоп игра"`.

---

## Сценарии

Все сценарии используют только субагентов (`use_candidate_agent: true`); диалог ведёт агент-кандидат по подсказкам и контексту.

| Файл | Цель (что проверяет) | Запуск |
|------|----------------------|--------|
| **scenarios/scenario_1.json** | Senior Backend, адаптивность вверх, сильный фидбек | `python -m interview_coach --scenario scenarios/scenario_1.json` |
| **scenarios/scenario_2.json** | Java/ML mismatch, off-topic, knowledge_gaps | `python -m interview_coach --scenario scenarios/scenario_2.json` |
| **scenarios/scenario_3.json** | Junior честный, упрощение/подсказки, roadmap | `python -m interview_coach --scenario scenarios/scenario_3.json` |
| **scenarios/scenario_4.json** | Middle Python, стандартный прогон | `python -m interview_coach --scenario scenarios/scenario_4.json` |
| **scenarios/scenario_5.json** | Противоречия, вымышленные термины, встречные вопросы | `python -m interview_coach --scenario scenarios/scenario_5.json` |

Запуск из корня проекта с `PYTHONPATH=src`. Логи по умолчанию — в текущей директории; для вывода в `output/` используйте `--log-path output/interview_log_N.json` и `--agents-thoughts-path output/interview_agents_thoughts_N.json`.

---

## Зависимости между модулями

- **config:** читает .env, отдаёт Settings; не зависит от остальных.
- **models:** Pydantic-модели для логов и фидбэка; не зависят от оркестрации.
- **prompts:** InterviewContext и системные промпты; зависят только от context.
- **session_logger:** интерфейсы и файловые логгеры; зависят от models.
- **reply_provider:** использует config (через factory), prompts, orchestration (IReplyProvider), graph/build, langgraph_reply_provider; создаёт LangGraphReplyProvider с графом из LangGraph.
- **orchestration:** определяет IReplyProvider и run_one_turn; использует session_logger, models (косвенно через логгеры).
- **run_session:** использует config, session_logger, orchestration, feedback, reply_provider (внедряется), prompts (через context).
- **__main__:** использует config, run_session, reply_provider, prompts; точка входа.

Таким образом, один «ход» диалога — это два последовательных вызова LLM (Observer, затем Interviewer) через один граф LangGraph (фаза `turn`): сначала invoke с `interrupt_after=["observer"]` для инструкции Observer, затем invoke с `skip_observer=True` для ответа Interviewer. После каждого хода обновляются оба лога и история. В конце сессии выполняются вызовы графа в фазе `final`: Evaluator (анализ диалога, technical_review, soft_skills, roadmap) и Manager (решение о найме); их выводы парсятся в структурированный фидбэк и сохраняются в основном логе и в логе мыслей агентов.
