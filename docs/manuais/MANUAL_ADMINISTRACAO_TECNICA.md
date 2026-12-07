# Manual de Administração Técnica — SIGDEI

## 1. Arquitetura Operacional
- **Frontend:** HTML5/CSS3/JS estático + `Chart.js` local (`sistema/frontend/`).
- **Backend:** Django 5.2 + DRF (`sistema/backend/`), portas `8000` (WSGI Waitress/Gunicorn).
- **Banco de Dados:** PostgreSQL 16 (`sigdei`, role `sigdei_app`, `127.0.0.1:5432`).
- **IA Local:** Ollama (`127.0.0.1:11434`, `qwen2.5:1.5b` + `llama3.2:3b`).

## 2. Rotinas Essenciais
- **Status e diagnóstico:** `scripts/status_windows.ps1` / `scripts/diagnose_windows.ps1` (ou `.sh` no Linux).
- **Healthcheck HTTP:** `GET /health/live/` e `GET /health/ready/` (sem expor segredos).
- **Backup e restauração:** `scripts/backup/backup_database.ps1` (gera `.dump` + `.sha256`) e `restore_database.ps1` (sempre validar primeiro em banco isolado).
- **Atualização:** Seguir [ATUALIZACAO_SISTEMA.md](file:///c:/Users/GiovanaJacobucciNano/Desktop/gafia/gafia/docs/ATUALIZACAO_SISTEMA.md) com backup prévio obrigatório.
- **Segurança:** Manter `DJANGO_DEBUG=0` em produção, rotacionar `DJANGO_SECRET_KEY` e `DB_PASSWORD` se houver suspeita de exposição, e manter PostgreSQL (`5432`) e Ollama (`11434`) restritos a `127.0.0.1`.
