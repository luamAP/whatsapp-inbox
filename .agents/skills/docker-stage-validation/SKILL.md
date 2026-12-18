---
name: docker-stage-validation
description: >-
  Use this skill when validating a whatsapp-inbox stage end-to-end in Docker
  (rebuild, migrate, Django checks, pytest, Vitest, Vite build, SMTP check),
  especially inside /swarm sessions where workers cannot access the Docker socket.
---

# Validação Docker de Etapa (`whatsapp-inbox`)

## Quem executa
- O socket Docker fica fora do sandbox: todo `docker compose ...` exige `BypassSandbox: true`
  (tente sandboxed primeiro; repita com o mesmo `toolSummary`).
- Em `/swarm`, workers **não** rodam Docker. Fluxo: autores fazem `python3 -m py_compile` → `verifier`
  faz auditoria estática e posta `@coordinator [ready-for-docker]` → **coordinator** roda os comandos
  abaixo e devolve as saídas reais no board.

## Sequência (parar no primeiro erro)
1. Se `backend/requirements.txt` mudou: `docker compose up -d --build backend celery_worker celery_beat`
   (`WaitMsBeforeAsync: 10000`, `NotificationTimeoutSeconds: 300`).
2. `docker compose ps` (esperado `6/6 healthy`).
3. `docker compose exec -T backend python manage.py migrate --noinput`
4. `docker compose exec -T backend python manage.py check`
5. `docker compose exec -T backend python manage.py makemigrations --check --dry-run`
6. `docker compose exec -T backend pytest -v`
7. `docker compose exec -T frontend npm test -- --run && docker compose exec -T frontend npm run build`
8. `python3 scripts/update_maps.py --check && git status --short`

## Armadilhas conhecidas (já ocorreram)
- **`.env` alterado:** `restart` não recarrega `env_file`. Use `docker compose up -d backend celery_worker`.
- **Estado perdido em `BaseService`:** gravar contador/flag (ex.: `attempts`) dentro de `_run()` e depois
  lançar `DomainError` faz o `transaction.atomic()` desfazer a gravação. Retorne um resultado de erro do
  `_run()` e lance a exceção **fora** do bloco atômico.
- **`register_post_commit` / `on_commit` em testes:** só dispara com `@pytest.mark.django_db(transaction=True)`;
  sem isso `mail.outbox` fica vazio e revogações não acontecem.
- **SMTP Django:** `EmailBackend.open()` pula `SMTP AUTH` se `EMAIL_HOST_PASSWORD` estiver vazio. O Zimbra
  responde `554 5.7.1 Client host rejected` só no envio. Use `test_smtp_connection --check-only`
  (já bloqueia credenciais ausentes) e confira `auth_configured=True`.
