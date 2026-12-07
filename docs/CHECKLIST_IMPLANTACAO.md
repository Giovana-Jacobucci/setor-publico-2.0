# Checklist de Implantação — SIGDEI

| Categoria | Item | Status | Evidência / Observação |
|---|---|---|---|
| Infraestrutura | Equipamento, SO definitivo, IP, DNS, HTTPS | PENDENTE_CLIENTE | Ver `PENDENCIAS_IMPLANTACAO.md` |
| Aplicação | Python 3.12+/3.14, dependências, `.env.example`, `/health/live/`, `/health/ready/` | VALIDADO | `pip check` OK; `check --deploy` sem erros |
| Banco | PostgreSQL 16, role `sigdei_app`, migrations, 4 views, `seed_initial` | VALIDADO | 26 tabelas, 4 views, 107 constraints |
| IA | Ollama `0.40.16`, `qwen2.5:1.5b`, `llama3.2:3b`, `ToolRegistry`, auditoria | VALIDADO | `ollama_evaluation_parte8.json` |
| Segurança | JWT, `bcrypt`, anti-SQLi/XSS/IDOR, sigilo PROCON, portas locais | VALIDADO | `test_parte8_audit.py` + `users.tests` |
| Continuidade | Backup `pg_dump -Fc` + SHA-256 + restauração isolada testada | VALIDADO | `sigdei_20261125_080827.dump` restaurado OK |
| Entrega | Manuais, treinamento, roteiro, pacote ZIP + SHA-256 | VALIDADO | `releases/sigdei-1.0.0-rc.1.zip` |
