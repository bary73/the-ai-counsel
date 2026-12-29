#!/usr/bin/env bash
# Run with bash from the deployment checkout after git pull --ff-only.
set -euo pipefail
cd "$(dirname "$0")"
base=(docker compose -p counsel-local -f compose.local.yaml)
full=("${base[@]}" -f compose.brain.yaml)
if ! docker inspect --format '{{.State.Running}}' barnet-auth-proxy 2>/dev/null | grep -qx true; then
    echo "Nie znaleziono aktywnego barnet-auth-proxy. Kontenery pozostają bez zmian."
    exit 1
fi
"${full[@]}" config -q
"${base[@]}" build counsel
docker run --rm --network none --entrypoint /app/.venv/bin/python counsel-local:0.16.2 -m unittest discover -s tests -p test_barnet_expert.py
"${full[@]}" up -d --wait --pull never --force-recreate brain-reader
"${full[@]}" up -d --wait --pull never counsel
curl -fsS http://127.0.0.1:8010/api/health
echo
"${full[@]}" exec -T counsel /app/.venv/bin/python - <<'PY'
import httpx
from backend.settings import get_settings
from backend.expert import matches

if not any(matches(p.council_models, p.chairman_model)
           for p in get_settings().council_presets if p.name == "BARNET – EXPERT"):
    raise SystemExit("Sprawdź zestaw BARNET – EXPERT. Nie znaleziono pasującego składu.")
print("Skład EXPERT OK")
PY
python3 - <<'PY'
import json
import urllib.request
from urllib.error import URLError
base = "http://127.0.0.1:8010"
req = urllib.request.Request(base + "/api/expert/brain",
    data=json.dumps(dict(dataset="barnet_brain", query="The AI Counsel")).encode(),
    headers={"Origin":base,"Sec-Fetch-Site":"same-origin","Content-Type":"application/json"})
try:
    with urllib.request.urlopen(req,timeout=70) as response:
        if not json.load(response).get("text"):
            raise SystemExit("MCP nie zwrócił tekstu. Sprawdź zbiór barnet_brain.")
except (URLError, TimeoutError):
    raise SystemExit("Brak odczytu MCP. Sprawdź adres BRAIN_LOCAL_MCP i stan brain-reader. Rada może pracować bez pamięci.")
print("Odczyt BARNET Brain OK. Test nie wysyła treści do rady.")
PY
