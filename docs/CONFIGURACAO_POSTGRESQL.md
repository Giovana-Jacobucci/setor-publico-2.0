# CONFIGURAÇÃO E INSTALAÇÃO DO POSTGRESQL — SIGDEI

> **Banco Oficial:** PostgreSQL 16+ (`RNF03`)  
> **Nota Importante:** O SIGDEI **não utiliza SQLite** e não possui fallback silencioso para SQLite. Caso a conexão PostgreSQL ou as variáveis de ambiente estejam ausentes, o Django recusará a inicialização com mensagem explícita (`ImproperlyConfigured`).

---

## 1. Pré-requisitos

- **Python:** 3.11, 3.12 ou superior compatível com Django 5.2 (`.venv` dedicado).
- **PostgreSQL:** Versão **16** (recomendada) ou 15+, disponível via instalação nativa (Windows ou Linux), binários locais de usuário ou Docker opcional.
- **Porta padrão:** `5432` em `127.0.0.1`.

---

## 2. Opções de Instalação do Servidor PostgreSQL

### 2.1 Instalação no Windows (Nativa ou Binários em Espaço de Usuário)

**Opção A — Instalador Oficial (com permissão de Administrador):**
```powershell
winget install --id PostgreSQL.PostgreSQL.16 --source winget
```
*(Anote a senha administrativa definida para o superusuário `postgres` e informe-a em `PG_ADMIN_PASSWORD` apenas ao rodar `scripts/setup_postgres.py`).*

**Opção B — Instância Local em Espaço de Usuário (sem exigir UAC Administrativo):**
Caso a estação de desenvolvimento não possua privilégios de Administrador do Windows, extraia os binários oficiais `postgresql-16.x-windows-x64-binaries.zip` em `%LOCALAPPDATA%\Programs\PostgreSQL\16` e inicialize o cluster UTF-8:
```powershell
$pgBin = "$env:LOCALAPPDATA\Programs\PostgreSQL\16\pgsql\bin"
$pgData = "$env:LOCALAPPDATA\Programs\PostgreSQL\16\data"
& "$pgBin\initdb.exe" -D $pgData -U postgres -A scram-sha-256 --pwprompt -E UTF8 --locale=C
& "$pgBin\pg_ctl.exe" -D $pgData -l "$pgData\postgresql.log" start
```

### 2.2 Instalação no Linux (Ubuntu/Debian ou RHEL/Fedora)

**Ubuntu / Debian:**
```bash
sudo apt update
sudo apt install -y postgresql-16 postgresql-client-16 python3-venv
sudo systemctl enable --now postgresql
```

**RHEL / Rocky / Fedora:**
```bash
sudo dnf install -y postgresql16-server postgresql16
sudo postgresql-setup --initdb
sudo systemctl enable --now postgresql
```

### 2.3 Instalação Opcional via Docker Compose (Desenvolvimento)
O repositório disponibiliza em `deploy/postgres/docker-compose.yml` um container opcional exclusivamente com PostgreSQL 16 (sem n8n, Redis ou serviços extras):
```bash
cp deploy/postgres/.env.example deploy/postgres/.env
# Edite deploy/postgres/.env definindo uma senha segura em DB_PASSWORD
docker compose -f deploy/postgres/docker-compose.yml --env-file deploy/postgres/.env up -d
```

---

## 3. Configuração das Variáveis de Ambiente (`.env`)

Na raiz do projeto (`gafia/`), copie `.env.example` para `.env` (o arquivo `.env` está protegido no `.gitignore` e jamais deve ser versionado):

```bash
cp .env.example .env
```

Preencha os valores obrigatórios no `.env` (substituindo `<GERE_CHAVE_SEGURA>` e `<DEFINA_SENHA_FORTE>`):

```env
DJANGO_SECRET_KEY=<GERE_CHAVE_SEGURA>
DJANGO_DEBUG=1
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1

DB_ENGINE=django.db.backends.postgresql
DB_NAME=sigdei
DB_USER=sigdei_app
DB_PASSWORD=<DEFINA_SENHA_FORTE>
DB_HOST=127.0.0.1
DB_PORT=5432

DJANGO_CORS_ALLOWED_ORIGINS=http://127.0.0.1:5500,http://localhost:5500

OLLAMA_URL=http://127.0.0.1:11434
OLLAMA_ROUTER_MODEL=qwen2.5:1.5b
OLLAMA_RESPONSE_MODEL=llama3.2:3b
OLLAMA_TIMEOUT_SECONDS=60
OLLAMA_MAX_TOOL_CALLS=3
```

> **Separação de Contas:** Nunca configure `DB_USER=postgres` para a aplicação. Em modo de produção (`DJANGO_DEBUG=0`), o módulo `app/env_config.py` bloqueia explicitamente o uso da superconta `postgres`.

---

## 4. Criação do Banco `sigdei`, Role `sigdei_app`, Migrations e Seeds

### Execução Automatizada Completa

- **No Windows (PowerShell):**
  ```powershell
  .\scripts\setup_windows.ps1
  ```
- **No Linux (Bash):**
  ```bash
  chmod +x scripts/setup_linux.sh
  ./scripts/setup_linux.sh
  ```

### Execução Passo a Passo Manual

1. **Criar/sincronizar role `sigdei_app` e banco `sigdei` (idempotente, sem `DROP DATABASE`):**
   ```bash
   # Se o superusuário postgres exigir senha administrativa:
   # defina PG_ADMIN_PASSWORD temporariamente na sessão antes do comando
   python scripts/setup_postgres.py
   ```
   *(Para servidor de produção, adicione a flag `--production` para criar a role com `NOCREATEDB`).*

2. **Validar configuração e conexão do Django:**
   ```bash
   python sistema/backend/manage.py check
   python sistema/backend/manage.py makemigrations --check --dry-run
   ```

3. **Aplicar migrations oficiais no PostgreSQL:**
   ```bash
   python sistema/backend/manage.py migrate --plan
   python sistema/backend/manage.py migrate
   python sistema/backend/manage.py showmigrations
   ```

4. **Executar os seeds iniciais oficiais (idempotentes):**
   ```bash
   python sistema/backend/manage.py seed_initial
   ```
   *(Também podem ser executados individualmente: `seed_setores`, `seed_dominios`, `seed_campos_setoriais`, `seed_catalogo_indicadores`, `seed_configuracao_inicial`).*

5. **Executar a bateria de testes da fundação em PostgreSQL real:**
   ```bash
   python sistema/backend/manage.py test users sector ai_docs
   ```

---

## 5. Diagnóstico de Erros Comuns

| Sintoma / Mensagem | Causa Provável | Solução |
| --- | --- | --- |
| `ImproperlyConfigured: Configuração do PostgreSQL incompleta. Defina no arquivo .env: DB_PASSWORD` | Arquivo `.env` não foi criado ou `DB_PASSWORD` está em branco. | Copie `.env.example` para `.env` na raiz e preencha `DB_PASSWORD`. |
| `OperationalError: connection to server at "127.0.0.1", port 5432 failed: Connection refused` | O serviço PostgreSQL não está em execução ou usa porta diferente. | Inicie o serviço (`Start-Service postgresql*` / `pg_ctl start` no Windows; `sudo systemctl start postgresql` no Linux) e confira `DB_PORT`. |
| `OperationalError: password authentication failed for user "sigdei_app"` | A senha em `.env` diverge da senha gravada na role do PostgreSQL. | Reexecute `python scripts/setup_postgres.py` (informando `--admin-password` se necessário) para sincronizar a senha da role `sigdei_app`. |
| `permission denied to create database "test_sigdei"` ao rodar `manage.py test` | A role `sigdei_app` foi criada com `--production` (`NOCREATEDB`) em ambiente de desenvolvimento. | Em ambiente de desenvolvimento/CI, execute `python scripts/setup_postgres.py` sem `--production` para habilitar a criação do banco temporário de testes do Django. |
| `ImproperlyConfigured: Fallback para SQLite não é permitido` | `DB_ENGINE` foi alterado para `sqlite3`. | Restaure `DB_ENGINE=django.db.backends.postgresql`. |
