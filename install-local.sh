#!/usr/bin/env bash
# First installation only. Run from a fresh checkout with a local Docker daemon.
set -euo pipefail
cd "$(dirname "$0")"
fail() { echo "$*" >&2; exit 1; }
for cmd in docker python3 curl git; do command -v "$cmd" >/dev/null || fail "Brak: $cmd"; done
[[ -z $(git status --porcelain --ignored) ]] || fail "Użyj czystej kopii repozytorium."
[[ -z ${DOCKER_HOST:-} && $(docker context inspect --format '{{.Endpoints.docker.Host}}') == unix://* ]] || fail "Wymagany lokalny Docker."
docker version --format 'Docker {{.Server.Version}}'
docker compose version
dc=(docker compose --env-file /dev/null -p counsel-local -f compose.local.yaml)
"${dc[@]}" config -q
containers=$(docker ps -aq --filter label=com.docker.compose.project=counsel-local)
volumes=$(docker volume ls -q --filter name=^counsel-local_state$)
[[ -z "$containers$volumes" ]] || fail "Projekt lub wolumen już istnieje. Sprawdź docker compose -p counsel-local -f compose.local.yaml ps -a"
df -h . "$(docker info --format '{{.DockerRootDir}}')"
free -h
python3 - <<'PY'
import socket
with socket.socket() as sock:
    sock.bind(("127.0.0.1",8010))
PY
[[ ${1:-} == --install ]] || { echo "Kontrola wstępna OK. Instalacja: bash install-local.sh --install"; exit 0; }
"${dc[@]}" build counsel
cleanup() {
  echo "Start nieudany. Zatrzymuję tylko nowy projekt, zachowuję dane." >&2
  "${dc[@]}" down || true
}
trap cleanup ERR
"${dc[@]}" up -d --no-build --wait --wait-timeout 150
test "$("${dc[@]}" port counsel 8001)" = "127.0.0.1:8010"
curl --noproxy '*' -fsS --max-time 10 http://127.0.0.1:8010/api/health | python3 -c 'import json,sys; d=json.load(sys.stdin); sys.exit(0 if d.get("status")=="ok" and d.get("service")=="The AI Counsel API" else 1)'
curl --noproxy '*' -fsS --max-time 10 http://127.0.0.1:8010/ | grep -i '<html' >/dev/null
trap - ERR
echo "OK: The AI Counsel, API i WWW na 127.0.0.1:8010"
