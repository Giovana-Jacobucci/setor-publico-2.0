# Manual de Instalação — Linux (Ubuntu/Debian — Preparado, Não Executado Localmente)

> **Aviso de validação:** Este procedimento foi preparado seguindo padrões Linux (Ubuntu/Debian + `systemd` + `Gunicorn` + `Nginx`/`Caddy`), mas **não foi executado em servidor Linux real** nesta etapa pois o ambiente de validação disponível é Windows 11.

## 1. Pré-requisitos (Ubuntu/Debian)
- `python3`, `python3-venv`, `postgresql-16`, `ollama`, `nginx` ou `caddy`.

## 2. Instalação
```bash
chmod +x scripts/install_linux.sh scripts/start_linux.sh scripts/stop_linux.sh scripts/status_linux.sh scripts/diagnose_linux.sh
./scripts/database/initialize_database.sh
./scripts/install_linux.sh
ollama pull qwen2.5:1.5b && ollama pull llama3.2:3b
.venv/bin/python sistema/backend/manage.py bootstrap_secretario
```

## 3. Serviço `systemd` e HTTPS
- Copiar `deployment/linux/sigdei.service.example` para `/etc/systemd/system/sigdei.service` (ajustando caminhos e usuário sem privilégio `root`).
- Configurar `deployment/reverse_proxy/nginx.conf.example` ou `Caddyfile.example` com certificado TLS interno autorizado.
