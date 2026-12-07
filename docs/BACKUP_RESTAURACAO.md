# Política Técnica de Backup e Restauração — SIGDEI

## 1. Escopo e Criticidade
Os backups do banco `sigdei` (PostgreSQL 16) contêm usuários, hashes `bcrypt`, empresas, atendimentos, registros restritos do PROCON, auditoria e histórico do assistente. Devem ser armazenados em diretório protegido com acesso restrito e, preferencialmente, copiados para unidade física distinta do servidor principal.

## 2. Proposta Técnica (Sujeita a Aprovação Institucional)
- **Frequência sugerida:** Backup diário automatizado (`pg_dump -Fc`) fora do horário de expediente + retenção configurável (`BACKUP_RETENTION_DAYS=14`).
- **Integridade:** Geração automática de arquivo `.sha256` e validação de tamanho > 0 antes de aplicar retenção.
- **Scripts disponíveis:**
  - Windows: `scripts/backup/backup_database.ps1` e `scripts/backup/restore_database.ps1`
  - Linux: `scripts/backup/backup_database.sh` e `scripts/backup/restore_database.sh`

## 3. RPO e RTO
- **RPO / RTO definitivos:** A definir pela Prefeitura conforme política institucional. Com backup diário, o RPO técnico máximo é de 24 horas; o RTO local medido para geração/restauração de banco de referência é inferior a 1 minuto (variando conforme volume futuro).

## 4. Recuperação de Falhas
- **Ollama offline/modelo ausente:** O SIGDEI operacional continua funcionando; verificar `ollama serve` e `ollama list`.
- **PostgreSQL indisponível:** Verificar serviço `postgresql` e conectividade `127.0.0.1:5432` antes de qualquer restauração.
- **Restauração:** Sempre testar primeiro em banco isolado (`sigdei_restore_test`); restauração em produção exige autorização explícita (`-ConfirmProductionOverwrite` / `--confirm-production`).
