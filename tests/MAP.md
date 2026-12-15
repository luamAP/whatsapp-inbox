# Mapa Secundário — `tests/`

Voltar ao mapa principal: [`../MAP.md`](../MAP.md)

---

## Estrutura de Testes

| Caminho | Tipo | Descrição |
|---|---|---|
| `etapa0/` | Pasta | Suíte automatizada da v1 / Etapa 0 (`unittest.TestCase`, compatível com `python3 -m unittest` e `pytest`). |
| [`etapa0/__init__.py`](etapa0/__init__.py) | Arquivo | Inicializador do pacote de testes da Etapa 0. |
| [`etapa0/test_preflight_script.py`](etapa0/test_preflight_script.py) | Arquivo | Testes unitários/CLI de `scripts/preflight_vm.sh` com stubs em `PATH`, validação de sanitização (`RNF-02`), `--use-container-apikey`, aliases e degradação graciosa (`SKIPPED` / `DOCKER_UNAVAILABLE`). |
| [`etapa0/test_repo_baseline.py`](etapa0/test_repo_baseline.py) | Arquivo | Testes do baseline Git (`main`), regras do `.gitignore` (`git check-ignore`) e integridade dos mapas e documentos da Etapa 0. |
| [`scripts/`](scripts/) | Pasta | Testes do utilitário `scripts/update_maps.py` (pacote `tests/scripts/`). |
| [`scripts/__init__.py`](scripts/__init__.py) | Arquivo | Inicializador do pacote de testes de scripts. |
| [`scripts/test_update_maps.py`](scripts/test_update_maps.py) | Arquivo | Testes de `--check`/`--write` de `scripts/update_maps.py` (divergências, criação de mapas, preservação de conteúdo humano, proteção de `referencias/` e ignores). |
