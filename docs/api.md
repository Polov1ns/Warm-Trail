# API-контракти та схеми даних (ПР14)

## `GET /api/health`
Перевіряє сховище та стан процесу без виклику провайдера й без повернення секретів.

```json
{
  "status": "ok",
  "version": "dev",
  "provider": "mock",
  "model": "mock-shelter-v1",
  "mode": "mock",
  "storage": "ok",
  "extra": {"index": "not_loaded"},
  "uptime_s": 1.4
}
```

## `POST /api/v1/prototype/evaluate`
Приклад запиту:

```json
{
  "case_id": "case_house_calm_cat",
  "input_summary": "Спокійний графік, шукаємо лагідну кішку."
}
```

Успішна відповідь (`200 OK`):

```json
{
  "request_id": "b401f450-45f9-428a-954b-42de39794dc7",
  "evaluation": {
    "compatibility_verdict": "compatible",
    "recommended_pet_species": "Кішка",
    "risk_flags": [],
    "summary": "Умови загалом підходять для адаптації спокійної кішки за умови базової підготовки житла."
  }
}
```

`case_id` необов'язковий; без нього mock формує стандартну умовну рекомендацію. Невідомий `case_id` повертає `404`.

Помилка провайдера має єдиний формат:

```json
{
  "error": {
    "kind": "unavailable",
    "message": "Провайдер тимчасово недоступний.",
    "retryable": true,
    "request_id": "b401f450-45f9-428a-954b-42de39794dc7"
  }
}
```

HTTP-статус відповідає контрольованій помилці провайдера (наприклад, `503` для `unavailable`, `501` для ще не реалізованого провайдера). Контракти запитів, результатів і помилок описані Pydantic-моделями в `app/schemas.py`.