# Procedimento de Atualização e Rollback — SIGDEI

## 1. Atualização Controlada
1. Verificar versão atual em `VERSION` e notas em `CHANGELOG.md`.
2. Executar backup completo (`scripts/backup/backup_database.ps1` ou `.sh`) e conferir `.sha256`.
3. Validar em ambiente de testes: instalar dependências (`pip install -r sistema/backend/requirements.txt`), rodar `manage.py check`, `manage.py migrate --plan`, `manage.py migrate` e suíte `manage.py test users sector reports ai_docs --noinput`.
4. Em janela de manutenção autorizada, parar o serviço (`stop_windows.ps1`/`stop_linux.sh`), atualizar código preservando `.env`, aplicar `migrate`, `seed_initial`, `collectstatic --noinput` e reiniciar.
5. Verificar `/health/ready/` e logs.

## 2. Estratégia de Rollback
- **Código sem alteração de schema:** Restaurar versão anterior do código e reiniciar o serviço.
- **Com migrations incompatíveis:** Não presumir que reverter código reverte o banco; avaliar `migrate <app> <migration_anterior>` ou restauração do backup pré-atualização mediante autorização institucional (devido ao risco de perda de registros pós-janela).
