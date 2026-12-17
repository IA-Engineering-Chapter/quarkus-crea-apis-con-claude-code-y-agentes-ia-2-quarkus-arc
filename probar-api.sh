#!/usr/bin/env bash
# Prueba curso-quarkus-api con curl: token CSRF, login y CRUD de clientes.
# Uso: ./probar-api.sh             crea un cliente y lo deja en la base
#      ./probar-api.sh --limpiar   además lo elimina al final
# Variables opcionales: URL, ADMIN_EMAIL, ADMIN_PASSWORD
set -euo pipefail

URL="${URL:-http://localhost:8080}"
ENV_FILE="$(dirname "$0")/curso-quarkus-api/.env"
leer() { [ -f "$ENV_FILE" ] && sed -n "s/^$1=//p" "$ENV_FILE" | tr -d '\r' | head -1 || true; }
ADMIN_EMAIL="${ADMIN_EMAIL:-$(leer ADMIN_EMAIL)}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:-$(leer ADMIN_PASSWORD)}"
COOKIES="$(mktemp)"
trap 'rm -f "$COOKIES"' EXIT
TOKEN=""

# pedir <título> <status esperado> <método> <ruta> [json]; deja la respuesta en $BODY
pedir() {
  local titulo=$1 esperado=$2 metodo=$3 ruta=$4 json=${5:-} salida status
  local args=(-sS -m 60 -b "$COOKIES" -c "$COOKIES" -X "$metodo" -w '\n%{http_code}')
  [ "$metodo" != GET ] && args+=(-H "X-CSRF-TOKEN: $TOKEN")
  [ -n "$json" ] && args+=(-H 'Content-Type: application/json' -d "$json")
  salida="$(curl "${args[@]}" "$URL$ruta")" || { echo "No hay respuesta en $URL. ¿Está en marcha la aplicación?"; exit 1; }
  status="${salida##*$'\n'}"; BODY="${salida%$'\n'*}"
  if [ "$status" = "$esperado" ]; then echo "✓ $titulo ($status)"; else
    echo "✗ $titulo: respondió $status y se esperaba $esperado"; echo "${BODY:0:600}"; exit 1; fi
}

pedir "Token CSRF" 204 GET /api/auth/csrf
TOKEN="$(awk '$6 == "csrf-token" {print $7}' "$COOKIES")"
pedir "Login como admin" 200 POST /api/auth/login \
  "$(jq -nc --arg e "$ADMIN_EMAIL" --arg p "$ADMIN_PASSWORD" '{email: $e, password: $p}')"

EMAIL="ana$(date +%s)@example.com"
pedir "Crear cliente" 201 POST /api/customers "{\"name\":\"Ana\",\"lastName\":\"Pérez\",\"email\":\"$EMAIL\"}"
ID="$(jq -r .id <<<"$BODY")"
pedir "Buscar cliente $ID" 200 GET "/api/customers/$ID"
pedir "Actualizar cliente $ID" 200 PUT "/api/customers/$ID" "{\"name\":\"Ana María\",\"lastName\":\"Pérez\",\"email\":\"$EMAIL\"}"
pedir "Rechaza datos no válidos" 400 POST /api/customers '{"name":"","lastName":"","email":"x"}'
pedir "Listar clientes" 200 GET /api/customers
jq -r '.content[] | "    \(.id)  \(.name) \(.lastName)  \(.email)"' <<<"$BODY"
pedir "Listar usuarios" 200 GET /api/users
if [ "${1:-}" = --limpiar ]; then pedir "Eliminar cliente $ID" 204 DELETE "/api/customers/$ID"; fi
pedir "Logout" 204 POST /api/auth/logout
pedir "Sin sesión no hay acceso" 401 GET /api/customers
echo "Todo correcto."
