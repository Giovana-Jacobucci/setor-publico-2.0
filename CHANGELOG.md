# Changelog — SIGDEI

## [1.0.0-rc.1] — Candidato à Entrega (Partes 1 a 9)
### Adicionado
- Fundação PostgreSQL 16 (`sigdei`, role `sigdei_app`), remoção de SQLite, projetos, tarefas, ofícios, RAG e n8n.
- Autenticação JWT (`users`), primeiro acesso obrigatório, recuperação de senha em 3 etapas com uso único, `bcrypt` e matriz estrita de 3 perfis (`Secretário`, `Gestor`, `Colaborador`).
- Módulo `sector`: CNPJ numérico/alfanumérico (`RNF19`), cadastro automático de empresa sob concorrência, formulário dinâmico único (`RF39`), PROCON restrito (`RF37`/`RNF17`), idempotência e histórico compartilhado (`RF41`).
- 4 Views SQL PostgreSQL (`vw_ind_bp_base`, `vw_ind_pat_base`, `vw_ind_sebrae_base`, `vw_ind_fomento_eventos`), 26 indicadores setoriais e 4 cruzados (`IC-01`–`IC-04`) via `IndicatorFacade`.
- Dashboards HTML5/CSS3/JS com `Chart.js` local (`bar`/`line`/`doughnut`) e relatórios PDF backend via `ReportLab` (`reports`).
- Assistente GAFIA (`ai_docs`) com `qwen2.5:1.5b` + `llama3.2:3b` via Ollama local, 8 ferramentas fechadas (incluindo `projetar_tendencia_indicador`), `PERGUNTA_GERAL`, pré-filtro determinístico anti-SQLi/PROCON e `AuditoriaConsultaIA`.
- Endpoints `/health/live/` e `/health/ready/`, comando `seed_demo`, scripts operacionais Windows/Linux, backup/restauração PostgreSQL com SHA-256, templates `systemd`/`Caddy`/`Nginx` e manuais completos.

### Corrigido na Auditoria (Parte 8)
- `DEF-01`: inclusão de `reportlab` e `requests` em `sistema/backend/requirements.txt`.
- `DEF-02`: inclusão do app `reports` no workflow `.github/workflows/django.yml`.
- `DEF-03`: adição de `:focus-visible` em `style.css`.
- `DEF-04` e `DEF-05`: correção de roteamento do fallback e execução do pré-filtro anti-SQLi/PROCON antes do LLM.
