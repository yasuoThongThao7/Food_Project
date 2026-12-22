# Plug in real AI

1. Search integration is in `server/app/adapters/ai_search.py`; itinerary provider integrations are isolated in `server/app/adapters/groq_itinerary.py` and `server/app/adapters/deepseek_itinerary.py`.
2. Set the environment variables for the selected itinerary provider, `AI_TIMEOUT_MS`, `AI_MIN_CONF`, and `MOCK_AI=false`.
3. Keep the backend contract validation unchanged.

## Search adapter
- Request: `POST AI_SEARCH_URL`
- Multipart field: `image`
- Header: `Authorization: Bearer AI_SEARCH_KEY`
- Response: `{"predictions":[{"label":"mi-quang","confidence":0.91}]}`
- Adapt alternate upstream fields only in `map_response()`.

## Itinerary provider selection

Set `AI_ITINERARY_PROVIDER` to `deepseek` or `groq`. The default is `deepseek`; Groq remains available only when explicitly selected. Provider modules remain isolated so changing providers does not require changing the itinerary route or API contract. DeepSeek failures use the existing itinerary fallback and never trigger a Groq request.

`AI_ITINERARY_USE_BACKEND_DATA` defaults to `false`: `true` uses active backend
restaurants, while `false` fetches Da Nang restaurant candidates from OpenStreetMap
through Overpass, then retries with Nominatim if Overpass times out or returns no
candidates. Both requests are bounded by `OSM_TIMEOUT_MS` and identify the app with
`OSM_USER_AGENT`. If both OSM endpoints fail, the API returns an error rather than
falling back to backend candidates. External place details are saved only in the
itinerary snapshot; fields missing from OSM remain unknown. The UI provides OSM
attribution and a Google Images search link; it does not scrape Google Images. A
licensed Wikimedia Commons result may be shown with its author and license.

### Groq

- `AI_ITINERARY_URL` is the Groq Chat Completions endpoint, for example `https://api.groq.com/openai/v1/chat/completions`.
- `AI_ITINERARY_KEY` is the Groq API key; `AI_ITINERARY_MODEL` is the model ID enabled for your Groq account.

```env
AI_ITINERARY_PROVIDER=groq
AI_ITINERARY_URL=https://api.groq.com/openai/v1/chat/completions
AI_ITINERARY_KEY=your-groq-api-key
AI_ITINERARY_MODEL=your-enabled-groq-model
```

### DeepSeek

- `DEEPSEEK_API_KEY` is the DeepSeek API key; `DEEPSEEK_MODEL` defaults to `deepseek-flash`.
- The adapter uses the OpenAI-compatible Chat Completions API. The endpoint defaults to `https://api.deepseek.com/chat/completions`; `AI_ITINERARY_DEEPSEEK_URL` accepts either the OpenAI base URL (`https://api.deepseek.com`) or the full endpoint. Do not use the Anthropic base URL (`https://api.deepseek.com/anthropic`) with this adapter.
- DeepSeek itinerary requests use `AI_ITINERARY_TIMEOUT_MS` (default `120000` ms). This is separate from `AI_TIMEOUT_MS` used by the other AI adapters.
- The legacy `AI_ITINERARY_DEEPSEEK_KEY` and `AI_ITINERARY_DEEPSEEK_MODEL` variables remain supported when the direct variables are unset. Direct variables take priority.

```env
AI_ITINERARY_PROVIDER=deepseek
DEEPSEEK_API_KEY=your-deepseek-api-key
DEEPSEEK_MODEL=deepseek-flash
```

Both provider adapters receive Chat Completions JSON with `model`, system/user messages, `response_format: {"type":"json_object"}`, and itinerary profile/candidates as JSON.
- Expected message content: `{"plan":[{"slot":"breakfast","restaurantId":1,"foodId":1,"reason":"Phù hợp buổi sáng"}]}`.
- Each adapter maps `choices[0].message.content` into the existing plan format. Backend validation remains authoritative; malformed or unavailable AI responses use the existing fallback.
- Put the selected provider variables in the `.env` loaded by the backend process, set `MOCK_AI=false`, and restart the backend.

Start real mode:
```powershell
$env:MOCK_AI="false"; $env:JWT_SECRET="<long-random-secret>"
```

Test search: `curl -X POST -H "Authorization: Bearer $AI_SEARCH_KEY" -F "image=@fixture.jpg" "$AI_SEARCH_URL"`
Test itinerary adapter through the application or its HTTP-stub test; the selected provider adapter constructs the Chat Completions request and backend validates the returned plan.
