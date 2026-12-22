# Run
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
alembic upgrade head
python scripts\seed.py
# Owner verifies real data.
uvicorn app.main:app --reload
ruff check .
pytest -q
python scripts\check_contract.py
```

# Locust performance report
The Locust scenarios are in `locustfile.py`. Run Locust with CSV output and full
history, then generate a self-contained HTML report from the exported CSV files:
```powershell
python -m locust -f locustfile.py --headless --tags catalog-ccu --users 20 --spawn-rate 5 --run-time 5m --csv locust-results\catalog-20 --csv-full-history
python scripts\report_locust.py --input-dir locust-results --output locust-results\report.html
```
The report includes run and endpoint tables, failure details, and SVG charts.
It requires no charting package or external network access.
Use `LOCUST_WAIT_MIN` and `LOCUST_WAIT_MAX` to tune pacing per workload; for
example, a large-image upload can use `5` for both values to limit transfer volume.

# Environment variables
`DATABASE_URL` (default `sqlite:///./food_guide.db`), `SECRET_KEY`, `CORS_ORIGINS`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `AI_SEARCH_URL`, `AI_SEARCH_KEY`, `AI_ITINERARY_URL`, `AI_ITINERARY_KEY`, `AI_TIMEOUT_MS` (default `15000`), `AI_MIN_CONF` (default `0.4`), `MOCK_AI` (default `true`).

Food Itinerary defaults to DeepSeek. Set `DEEPSEEK_API_KEY` and optionally
`DEEPSEEK_MODEL` (default `deepseek-flash`). The endpoint defaults to
`https://api.deepseek.com/chat/completions`; `AI_ITINERARY_DEEPSEEK_URL`,
`AI_ITINERARY_DEEPSEEK_KEY`, and `AI_ITINERARY_DEEPSEEK_MODEL` remain supported
for compatibility, with `DEEPSEEK_API_KEY` and `DEEPSEEK_MODEL` taking priority.
The URL setting accepts the OpenAI base URL or the full `/chat/completions` endpoint;
the Anthropic `/anthropic` base URL is not compatible with this adapter.
DeepSeek itinerary requests wait up to 120 seconds by default; override with
`AI_ITINERARY_TIMEOUT_MS`. `AI_TIMEOUT_MS` continues to control the other AI adapters.
Set `AI_ITINERARY_PROVIDER=groq` only to explicitly select the existing Groq
itinerary adapter; DeepSeek failures do not switch providers.

Itinerary candidates use OpenStreetMap by default. Set
`AI_ITINERARY_USE_BACKEND_DATA=true` to use only active restaurants in the backend;
when false, candidates come from the configured Overpass endpoint
(`OSM_OVERPASS_URL`, timeout `OSM_TIMEOUT_MS`) and an OSM failure is returned
instead of silently switching to database data. OSM places are stored in the
itinerary snapshot, not inserted into the `restaurants` table. Details OSM does
not provide (such as price, rating, or opening hours) stay unknown in the response.
Overpass timeouts or empty results retry through OSM's Nominatim search endpoint
(`OSM_NOMINATIM_URL`) before returning an error; both requests use `OSM_TIMEOUT_MS`
and `OSM_USER_AGENT` (defaults identify this application).
The UI links to Google Images without scraping it; where a properly attributed
Wikimedia Commons image is available, the UI displays it with its license credit.

Itinerary generation accepts an optional `nearbyAddress` field. When provided,
the backend geocodes it with Nominatim and prioritizes nearby candidates; the
address is not persisted or sent to the AI provider. Authenticated users can
delete one itinerary with `DELETE /itinerary/{id}` or clear their own history
with `DELETE /itinerary`.
