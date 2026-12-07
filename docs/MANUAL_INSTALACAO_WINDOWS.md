# Manual de Instalação — Windows (PowerShell)

## 1. Pré-requisitos
- Python `3.12+` (testado em `3.14.10`)
- PostgreSQL `16` (`psql`, `pg_dump`, `pg_restore`)
- Ollama `0.40+` (`ollama pull qwen2.5:1.5b` e `ollama pull llama3.2:3b` com internet na instalação inicial)

## 2. Instalação Automatizada e Idempotente
No PowerShell, na raiz do repositório (`gafia/`):
```powershell
powershell -ExecutionPolicy Bypass -File scripts\install_windows.ps1
```
*(Caso o banco `sigdei` e a role `sigdei_app` ainda não existam, execute antes `powershell -ExecutionPolicy Bypass -File scripts\database\initialize_database.ps1`.)*

## 3. Configuração (`.env`)
Edite `.env` definindo `DJANGO_SECRET_KEY` forte e `DB_PASSWORD`. Em produção, defina `DJANGO_DEBUG=0`, `APP_ENV=production` e `DJANGO_ALLOWED_HOSTS` com o IP/domínio interno.

## 4. Primeiro Secretário
```powershell
.\.venv\Scripts\python.exe sistema\backend\manage.py bootstrap_secretario
```
Entregue a senha inicial ao Secretário por canal seguro; no 1º login o sistema exigirá troca de senha e frase de segurança.

## 5. Operação Diária, Diagnóstico e Backup
- **Iniciar:** `powershell -ExecutionPolicy Bypass -File scripts\start_windows.ps1`
- **Status / Diagnóstico:** `powershell -ExecutionPolicy Bypass -File scripts\diagnose_windows.ps1`
- **Encerrar:** `powershell -ExecutionPolicy Bypass -File scripts\stop_windows.ps1`
- **Backup / Restauração teste:** `powershell -ExecutionPolicy Bypass -File scripts\backup\backup_database.ps1` e `restore_database.ps1`
