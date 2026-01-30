# Mistral AI API

Проект использует OpenAI-совместимый клиент: `base_url` + `api_key` + `model`. Mistral предоставляет совместимый chat completions API.

---

## Ключ и консоль

- **API Keys:** https://console.mistral.ai/home?workspace_dialog=apiKeys  
- **Документация:** https://docs.mistral.ai/

---

## Настройка .env

```env
MISTRAL_API_KEY=<ваш ключ Mistral>
MISTRAL_BASE_URL=https://api.mistral.ai/v1
MISTRAL_MODEL=mistral-small-latest
```

---

## Модели (примеры для MISTRAL_MODEL)

| Модель | Описание |
|--------|----------|
| mistral-small-latest | Быстрая, экономичная |
| mistral-medium-latest | Более мощная |
| mistral-large-latest | Максимальные возможности |
| open-mistral-7b | Open-weight модель |

Актуальный список и лимиты — в [документации Mistral](https://docs.mistral.ai/).
