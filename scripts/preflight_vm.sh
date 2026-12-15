#!/usr/bin/env bash
# scripts/preflight_vm.sh
# Coleta estritamente somente leitura (read-only) das 7 verificacoes de pre-voo na VM.
# Nao usa set -e global para permitir degradacao graciosa entre blocos independentes.

set -u

# ---------------------------------------------------------------------------
# Variaveis de ambiente e aliases (DECISIONS.md §2.1)
# ---------------------------------------------------------------------------
EVOLUTION_CONTAINER="${EVOLUTION_CONTAINER:-${EVOLUTION_CONTAINER_NAME:-}}"
EVOLUTION_URL="${EVOLUTION_URL:-${EVOLUTION_BASE_URL:-}}"
EVOLUTION_API_KEY="${EVOLUTION_API_KEY:-}"
INSTANCE_NAME="${INSTANCE_NAME:-${EVOLUTION_INSTANCE_NAME:-suporte_glpi}}"
ZIMBRA_HOST="${ZIMBRA_HOST:-${ZIMBRA_SMTP_HOST:-}}"
ZIMBRA_PORT="${ZIMBRA_PORT:-${ZIMBRA_SMTP_PORT:-}}"
OUTPUT_FORMAT="${OUTPUT_FORMAT:-text}"
USE_CONTAINER_APIKEY=0
EFFECTIVE_API_KEY="$EVOLUTION_API_KEY"

# ---------------------------------------------------------------------------
# Ajuda CLI
# ---------------------------------------------------------------------------
print_help() {
  cat <<'EOF'
Uso: scripts/preflight_vm.sh [OPCOES]

Coleta estritamente somente leitura das 7 verificacoes de pre-voo na VM.

Opcoes CLI:
  -h, --help                     Exibe esta ajuda e sai com codigo 0.
  --format <text|json>           Formato de saida (padrao: text).
  --evolution-container <nome>   Nome ou ID do container da Evolution API.
  --evolution-url <url>          URL base da Evolution API (ex.: http://127.0.0.1:8080).
  --instance <nome>              Nome da instancia Evolution (padrao: suporte_glpi).
  --zimbra-host <host>           Hostname ou IP do servidor SMTP Zimbra.
  --zimbra-port <porta>          Porta SMTP Zimbra (ex.: 587 ou 465).
  --use-container-apikey         Quando EVOLUTION_API_KEY estiver vazia, le
                                 AUTHENTICATION_API_KEY em memoria via docker inspect
                                 para consultar [3/7] e [4/7] (sempre sanitizada).

Variaveis de ambiente opcionais (e aliases):
  EVOLUTION_CONTAINER / EVOLUTION_CONTAINER_NAME
  EVOLUTION_URL / EVOLUTION_BASE_URL
  EVOLUTION_API_KEY
  INSTANCE_NAME / EVOLUTION_INSTANCE_NAME   (padrao: suporte_glpi)
  ZIMBRA_HOST / ZIMBRA_SMTP_HOST
  ZIMBRA_PORT / ZIMBRA_SMTP_PORT
  OUTPUT_FORMAT                             (padrao: text)

Codigos de saida:
  0  Execucao concluida (mesmo com blocos SKIPPED, WARN ou DOCKER_UNAVAILABLE)
  2  Argumentos CLI invalidos
EOF
}

# ---------------------------------------------------------------------------
# Parsing de argumentos CLI
# ---------------------------------------------------------------------------
require_arg_value() {
  local flag="$1"
  local remaining="$2"
  if [[ "$remaining" -lt 2 ]]; then
    echo "Erro: a flag '$flag' exige um valor." >&2
    exit 2
  fi
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    -h|--help)
      print_help
      exit 0
      ;;
    --format)
      require_arg_value "$1" "$#"
      OUTPUT_FORMAT="$2"
      shift 2
      ;;
    --format=*)
      OUTPUT_FORMAT="${1#*=}"
      shift
      ;;
    --evolution-container)
      require_arg_value "$1" "$#"
      EVOLUTION_CONTAINER="$2"
      shift 2
      ;;
    --evolution-container=*)
      EVOLUTION_CONTAINER="${1#*=}"
      shift
      ;;
    --evolution-url)
      require_arg_value "$1" "$#"
      EVOLUTION_URL="$2"
      shift 2
      ;;
    --evolution-url=*)
      EVOLUTION_URL="${1#*=}"
      shift
      ;;
    --instance)
      require_arg_value "$1" "$#"
      INSTANCE_NAME="$2"
      shift 2
      ;;
    --instance=*)
      INSTANCE_NAME="${1#*=}"
      shift
      ;;
    --zimbra-host)
      require_arg_value "$1" "$#"
      ZIMBRA_HOST="$2"
      shift 2
      ;;
    --zimbra-host=*)
      ZIMBRA_HOST="${1#*=}"
      shift
      ;;
    --zimbra-port)
      require_arg_value "$1" "$#"
      ZIMBRA_PORT="$2"
      shift 2
      ;;
    --zimbra-port=*)
      ZIMBRA_PORT="${1#*=}"
      shift
      ;;
    --use-container-apikey)
      USE_CONTAINER_APIKEY=1
      shift
      ;;
    *)
      echo "Erro: flag ou argumento desconhecido: '$1'. Use --help para ajuda." >&2
      exit 2
      ;;
  esac
done

if [[ "$OUTPUT_FORMAT" != "text" && "$OUTPUT_FORMAT" != "json" ]]; then
  echo "Erro: formato invalido '$OUTPUT_FORMAT'. Valores aceitos: text, json." >&2
  exit 2
fi

# ---------------------------------------------------------------------------
# Sanitizacao rigorosa de segredos (RNF-02)
# ---------------------------------------------------------------------------
mask_secret() {
  local input_text="${1-}"
  if command -v python3 >/dev/null 2>&1; then
    _MASK_LITERAL_KEY="$EFFECTIVE_API_KEY" _MASK_RAW_KEY="$EVOLUTION_API_KEY" python3 -c '
import os, re, sys

text = sys.stdin.read()

for env_name in ("_MASK_LITERAL_KEY", "_MASK_RAW_KEY"):
    val = os.environ.get(env_name, "")
    if val:
        text = text.replace(val, "***REDACTED***")

# Mascara variaveis de ambiente com KEY, TOKEN, PASSWORD, SECRET ou PASS
text = re.sub(
    r"(?im)^([A-Za-z_][A-Za-z0-9_]*(?:KEY|TOKEN|PASSWORD|SECRET|PASS)[A-Za-z0-9_]*)=(.*)$",
    r"\1=***REDACTED***",
    text,
)

# Mascara campos JSON sensiveis (case-insensitive)
text = re.sub(
    r"(?i)(\"(?:apikey|token|authorization|x-api-key)\"\s*:\s*\")([^\"]*)(\")",
    r"\1***REDACTED***\3",
    text,
)

sys.stdout.write(text)
' <<<"$input_text"
  else
    local sanitized="$input_text"
    if [[ -n "$EFFECTIVE_API_KEY" ]]; then
      sanitized="${sanitized//"$EFFECTIVE_API_KEY"/***REDACTED***}"
    fi
    if [[ -n "$EVOLUTION_API_KEY" ]]; then
      sanitized="${sanitized//"$EVOLUTION_API_KEY"/***REDACTED***}"
    fi
    printf '%s' "$sanitized" | sed -E \
      -e 's/^([A-Za-z_][A-Za-z0-9_]*(KEY|TOKEN|PASSWORD|SECRET|PASS)[A-Za-z0-9_]*)=.*/\1=***REDACTED***/Ig' \
      -e 's/("(apikey|token|authorization|x-api-key)"[[:space:]]*:[[:space:]]*")[^"]*"/\1***REDACTED***"/Ig'
  fi
}

# ---------------------------------------------------------------------------
# Estado do Docker e leitura opcional de API key do container
# ---------------------------------------------------------------------------
DOCKER_STATE="OK"
if ! command -v docker >/dev/null 2>&1; then
  DOCKER_STATE="MISSING"
elif ! docker info >/dev/null 2>&1; then
  DOCKER_STATE="UNAVAILABLE"
fi

if [[ "$USE_CONTAINER_APIKEY" -eq 1 && -z "$EFFECTIVE_API_KEY" && "$DOCKER_STATE" == "OK" && -n "$EVOLUTION_CONTAINER" ]]; then
  _container_env="$(docker inspect "$EVOLUTION_CONTAINER" --format '{{range .Config.Env}}{{println .}}{{end}}' 2>/dev/null || true)"
  _extracted_key="$(printf '%s\n' "$_container_env" | awk -F= '/^AUTHENTICATION_API_KEY=/{sub(/^AUTHENTICATION_API_KEY=/, ""); print; exit}')"
  if [[ -n "$_extracted_key" ]]; then
    EFFECTIVE_API_KEY="$_extracted_key"
  fi
  unset _container_env _extracted_key
fi

# ---------------------------------------------------------------------------
# Armazenamento dos 7 resultados
# ---------------------------------------------------------------------------
declare -a CHECK_IDS=()
declare -a CHECK_NAMES=()
declare -a CHECK_STATUSES=()
declare -a CHECK_DETAILS=()

record_check() {
  local id="$1"
  local name="$2"
  local status="$3"
  local details="$4"
  local safe_details
  safe_details="$(mask_secret "$details")"
  CHECK_IDS+=("$id")
  CHECK_NAMES+=("$name")
  CHECK_STATUSES+=("$status")
  CHECK_DETAILS+=("$safe_details")
}

# ---------------------------------------------------------------------------
# [1/7] Rede Docker e Hostname (RF-01)
# ---------------------------------------------------------------------------
run_check_1() {
  local id="[1/7]"
  local name="Rede Docker e Hostname (RF-01)"
  if [[ "$DOCKER_STATE" == "MISSING" || -z "$EVOLUTION_CONTAINER" ]]; then
    record_check "$id" "$name" "SKIPPED" "docker ausente ou EVOLUTION_CONTAINER nao informado."
    return
  fi
  if [[ "$DOCKER_STATE" == "UNAVAILABLE" ]]; then
    record_check "$id" "$name" "DOCKER_UNAVAILABLE" "Docker daemon indisponivel (docker info falhou)."
    return
  fi

  local net_ls inspect_out rc_ls rc_inspect
  net_ls="$(docker network ls 2>&1)"
  rc_ls=$?
  inspect_out="$(docker inspect "$EVOLUTION_CONTAINER" --format '{{json .NetworkSettings.Networks}}' 2>&1)"
  rc_inspect=$?

  local details
  details="docker network ls (rc=$rc_ls):
$net_ls

docker inspect Networks (rc=$rc_inspect):
$inspect_out"

  if [[ "$rc_ls" -ne 0 || "$rc_inspect" -ne 0 ]]; then
    record_check "$id" "$name" "WARN" "$details"
  else
    record_check "$id" "$name" "OK" "$details"
  fi
}

# ---------------------------------------------------------------------------
# [2/7] Env Vars Auth/Webhook Evolution (RF-02)
# ---------------------------------------------------------------------------
run_check_2() {
  local id="[2/7]"
  local name="Env Vars Auth/Webhook Evolution (RF-02)"
  if [[ "$DOCKER_STATE" == "MISSING" || -z "$EVOLUTION_CONTAINER" ]]; then
    record_check "$id" "$name" "SKIPPED" "docker ausente ou EVOLUTION_CONTAINER nao informado."
    return
  fi
  if [[ "$DOCKER_STATE" == "UNAVAILABLE" ]]; then
    record_check "$id" "$name" "DOCKER_UNAVAILABLE" "Docker daemon indisponivel (docker info falhou)."
    return
  fi

  local env_raw rc_env env_filtered
  env_raw="$(docker inspect "$EVOLUTION_CONTAINER" --format '{{range .Config.Env}}{{println .}}{{end}}' 2>&1)"
  rc_env=$?
  if [[ "$rc_env" -ne 0 ]]; then
    record_check "$id" "$name" "WARN" "Falha ao inspecionar container '$EVOLUTION_CONTAINER': $env_raw"
    return
  fi

  env_filtered="$(printf '%s\n' "$env_raw" | grep -E '^(AUTHENTICATION_|WEBHOOK_)' || true)"
  if [[ -z "$env_filtered" ]]; then
    record_check "$id" "$name" "WARN" "Nenhuma variavel AUTHENTICATION_* ou WEBHOOK_* encontrada no container."
  else
    record_check "$id" "$name" "OK" "$env_filtered"
  fi
}

# ---------------------------------------------------------------------------
# [3/7] e [4/7] Consulta unica ao /webhook/find/<instancia> (RF-03 e RF-04)
# ---------------------------------------------------------------------------
run_checks_3_and_4() {
  local id3="[3/7]" name3="Eventos de Grupo Webhook (RF-03)"
  local id4="[4/7]" name4="Configuracao Atual do Webhook (RF-04)"

  if ! command -v curl >/dev/null 2>&1; then
    record_check "$id3" "$name3" "SKIPPED" "curl ausente."
    record_check "$id4" "$name4" "SKIPPED" "curl ausente."
    return
  fi

  if [[ -z "$EVOLUTION_URL" || -z "$EFFECTIVE_API_KEY" ]]; then
    record_check "$id3" "$name3" "SKIPPED" "EVOLUTION_URL ou EVOLUTION_API_KEY nao informado."
    record_check "$id4" "$name4" "SKIPPED" "EVOLUTION_URL ou EVOLUTION_API_KEY nao informado."
    return
  fi

  local endpoint="${EVOLUTION_URL%/}/webhook/find/${INSTANCE_NAME}"
  local raw_resp rc_curl safe_resp
  raw_resp="$(curl -fsS --max-time 10 -H "apikey: $EFFECTIVE_API_KEY" "$endpoint" 2>&1)"
  rc_curl=$?
  safe_resp="$(mask_secret "$raw_resp")"

  if [[ "$rc_curl" -ne 0 ]]; then
    record_check "$id3" "$name3" "WARN" "Falha na consulta GET $endpoint (rc=$rc_curl): $safe_resp"
    record_check "$id4" "$name4" "WARN" "Falha na consulta GET $endpoint (rc=$rc_curl): $safe_resp"
    return
  fi

  if command -v python3 >/dev/null 2>&1; then
    local parsed_3 parsed_4 status_3
    parsed_3="$(python3 -c '
import json, sys

raw = sys.stdin.read()
try:
    data = json.loads(raw)
except Exception as e:
    print(f"WARN|Resposta nao-JSON de /webhook/find: {e}\n{raw}")
    sys.exit(0)

obj = data.get("webhook", data) if isinstance(data, dict) else {}
if not isinstance(obj, dict):
    obj = {}

events = obj.get("events") or []
if not isinstance(events, list):
    events = [str(events)]

targets = ["GROUPS_UPDATE", "GROUP_UPDATE", "GROUPS_UPSERT", "GROUP_PARTICIPANTS_UPDATE"]
found = [ev for ev in targets if ev in events]
status = "OK" if ("GROUPS_UPDATE" in found or "GROUP_UPDATE" in found) else "WARN"
print(f"{status}|Eventos de grupo encontrados: {found}; todos eventos: {events}")
' <<<"$safe_resp")"
    status_3="${parsed_3%%|*}"
    local details_3="${parsed_3#*|}"
    record_check "$id3" "$name3" "$status_3" "$details_3"

    parsed_4="$(python3 -c '
import json, sys

raw = sys.stdin.read()
try:
    data = json.loads(raw)
except Exception as e:
    print(f"WARN|Resposta nao-JSON de /webhook/find: {e}\n{raw}")
    sys.exit(0)

obj = data.get("webhook", data) if isinstance(data, dict) else {}
if not isinstance(obj, dict):
    obj = {}

summary = {
    "enabled": obj.get("enabled"),
    "url": obj.get("url"),
    "webhookByEvents": obj.get("webhookByEvents", obj.get("byEvents")),
    "webhookBase64": obj.get("webhookBase64", obj.get("base64")),
    "headers": obj.get("headers"),
}
print("OK|" + json.dumps(summary, ensure_ascii=False))
' <<<"$safe_resp")"
    local status_4="${parsed_4%%|*}"
    local details_4="${parsed_4#*|}"
    record_check "$id4" "$name4" "$status_4" "$details_4"
  else
    record_check "$id3" "$name3" "OK" "Resposta bruta sanitizada: $safe_resp"
    record_check "$id4" "$name4" "OK" "Resposta bruta sanitizada: $safe_resp"
  fi
}

# ---------------------------------------------------------------------------
# [5/7] Disco e Recursos Docker (RF-05)
# ---------------------------------------------------------------------------
run_check_5() {
  local id="[5/7]"
  local name="Disco e Recursos Docker (RF-05)"

  if ! command -v df >/dev/null 2>&1; then
    record_check "$id" "$name" "SKIPPED" "comando df ausente."
    return
  fi

  local df_out rc_df avail_kb status="OK" alert_msg=""
  df_out="$(df -h . 2>&1)"
  rc_df=$?
  avail_kb="$(df -Pk . 2>/dev/null | awk 'NR==2 {print $4}')"

  if [[ "$rc_df" -ne 0 ]]; then
    status="WARN"
  elif [[ -n "$avail_kb" && "$avail_kb" =~ ^[0-9]+$ ]]; then
    # Limiar critico: < 10 GB (10485760 KB) frente a midia de 180 MB e retencao de 100 dias
    if [[ "$avail_kb" -lt 10485760 ]]; then
      status="WARN"
      alert_msg="ALERTA: espaco livre (${avail_kb} KB) critico frente ao teto de 180 MB por arquivo e retencao de 100 dias."
    fi
  fi

  local docker_df_section=""
  if [[ "$DOCKER_STATE" == "OK" ]]; then
    local ddf_out
    ddf_out="$(docker system df 2>&1)"
    docker_df_section="docker system df:
$ddf_out"
  elif [[ "$DOCKER_STATE" == "UNAVAILABLE" ]]; then
    docker_df_section="docker system df: DOCKER_UNAVAILABLE (daemon indisponivel)"
  else
    docker_df_section="docker system df: SKIPPED (docker ausente)"
  fi

  local details="df -h .:
$df_out"
  if [[ -n "$alert_msg" ]]; then
    details="$details

$alert_msg"
  fi
  details="$details

$docker_df_section"

  record_check "$id" "$name" "$status" "$details"
}

# ---------------------------------------------------------------------------
# [6/7] Conectividade SMTP Zimbra (RF-06)
# ---------------------------------------------------------------------------
run_check_6() {
  local id="[6/7]"
  local name="Conectividade SMTP Zimbra (RF-06)"

  if [[ -z "$ZIMBRA_HOST" || -z "$ZIMBRA_PORT" ]]; then
    record_check "$id" "$name" "SKIPPED" "ZIMBRA_HOST ou ZIMBRA_PORT nao informado."
    return
  fi

  if ! command -v nc >/dev/null 2>&1 || ! command -v openssl >/dev/null 2>&1; then
    record_check "$id" "$name" "SKIPPED" "nc ou openssl ausente."
    return
  fi

  local nc_out rc_nc tls_out rc_tls
  nc_out="$(nc -vz -w 5 "$ZIMBRA_HOST" "$ZIMBRA_PORT" 2>&1)"
  rc_nc=$?

  if [[ "$ZIMBRA_PORT" == "465" ]]; then
    tls_out="$(openssl s_client -connect "${ZIMBRA_HOST}:${ZIMBRA_PORT}" </dev/null 2>&1)"
    rc_tls=$?
  else
    tls_out="$(openssl s_client -starttls smtp -connect "${ZIMBRA_HOST}:${ZIMBRA_PORT}" </dev/null 2>&1)"
    rc_tls=$?
  fi

  local status="OK"
  if [[ "$rc_nc" -ne 0 || "$rc_tls" -ne 0 ]]; then
    status="WARN"
  fi

  local details="nc -vz -w 5 $ZIMBRA_HOST $ZIMBRA_PORT (rc=$rc_nc):
$nc_out

openssl s_client (rc=$rc_tls):
$tls_out"

  record_check "$id" "$name" "$status" "$details"
}

# ---------------------------------------------------------------------------
# [7/7] Portas TCP em Escuta na VM (RF-07)
# ---------------------------------------------------------------------------
run_check_7() {
  local id="[7/7]"
  local name="Portas TCP em Escuta na VM (RF-07)"

  if ! command -v ss >/dev/null 2>&1; then
    record_check "$id" "$name" "SKIPPED" "comando ss ausente."
    return
  fi

  local ss_out rc_ss ss_filtered
  ss_out="$(ss -tulnp 2>&1)"
  rc_ss=$?
  if [[ "$rc_ss" -ne 0 ]]; then
    record_check "$id" "$name" "WARN" "Falha ao executar ss -tulnp (rc=$rc_ss): $ss_out"
    return
  fi

  ss_filtered="$(printf '%s\n' "$ss_out" | grep -E '^(Netid|State)|:(80|443|3000|5173|5432|6379|8000|8080)([^0-9]|$)' || true)"
  record_check "$id" "$name" "OK" "$ss_filtered"
}

# ---------------------------------------------------------------------------
# Execucao dos 7 blocos
# ---------------------------------------------------------------------------
run_check_1
run_check_2
run_checks_3_and_4
run_check_5
run_check_6
run_check_7

# ---------------------------------------------------------------------------
# Emissao da saida (text ou json)
# ---------------------------------------------------------------------------
if [[ "$OUTPUT_FORMAT" == "json" ]]; then
  if ! command -v python3 >/dev/null 2>&1; then
    echo "Erro: python3 necessario para serializar --format json." >&2
    exit 1
  fi

  # Passa arrays via delimitador seguro para Python construir JSON 100% valido
  _sep=$'\x1e'
  _rec_sep=$'\x1d'
  _payload=""
  for i in "${!CHECK_IDS[@]}"; do
    _payload+="${CHECK_IDS[$i]}${_sep}${CHECK_NAMES[$i]}${_sep}${CHECK_STATUSES[$i]}${_sep}${CHECK_DETAILS[$i]}${_rec_sep}"
  done

  _META_INSTANCE="$INSTANCE_NAME" \
  _META_DOCKER="$DOCKER_STATE" \
  _PAYLOAD="$_payload" \
  python3 -c '
import json, os

raw = os.environ.get("_PAYLOAD", "")
records = [r for r in raw.split("\x1d") if r]
checks = []
summary = {"total": 0, "ok": 0, "warn": 0, "skipped": 0, "docker_unavailable": 0, "error": 0}

for rec in records:
    parts = rec.split("\x1e", 3)
    if len(parts) != 4:
        continue
    cid, cname, cstatus, cdetails = parts
    checks.append({
        "id": cid,
        "name": cname,
        "status": cstatus,
        "details": cdetails,
    })
    summary["total"] += 1
    key = cstatus.lower()
    if key in summary:
        summary[key] += 1

out = {
    "metadata": {
        "instance_name": os.environ.get("_META_INSTANCE", ""),
        "docker_state": os.environ.get("_META_DOCKER", ""),
        "output_format": "json",
        "read_only": True,
    },
    "checks": checks,
    "summary": summary,
}
print(json.dumps(out, ensure_ascii=False, indent=2))
'
else
  count_ok=0
  count_warn=0
  count_skipped=0
  count_docker_unavail=0

  echo "=== Pre-Voo Operacional VM (Read-Only) ==="
  echo "Instancia alvo: $INSTANCE_NAME | Docker: $DOCKER_STATE"
  echo ""

  for i in "${!CHECK_IDS[@]}"; do
    st="${CHECK_STATUSES[$i]}"
    case "$st" in
      OK) ((count_ok++)) ;;
      WARN) ((count_warn++)) ;;
      SKIPPED) ((count_skipped++)) ;;
      DOCKER_UNAVAILABLE) ((count_docker_unavail++)) ;;
    esac
    echo "${CHECK_IDS[$i]} ${CHECK_NAMES[$i]} ... [${st}]"
    printf '%s\n' "${CHECK_DETAILS[$i]}" | sed 's/^/  /'
    echo ""
  done

  echo "Resumo: OK=$count_ok WARN=$count_warn SKIPPED=$count_skipped DOCKER_UNAVAILABLE=$count_docker_unavail"
fi

exit 0
