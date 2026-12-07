# Relatório de Integração — SIGDEI (Parte 8)

## 1. Integração Backend ↔ PostgreSQL 16
- **Banco principal:** `sigdei` (`PostgreSQL 16.16`, `psycopg 3.3.9`).
- **Banco de testes isolado:** `test_sigdei`, criado e destruído por execução de suíte.
- **Integridade de schema:** 26 tabelas, 4 views SQL (`vw_ind_bp_base`, `vw_ind_fomento_eventos`, `vw_ind_pat_base`, `vw_ind_sebrae_base`), 107 constraints (`33 CHECK`, `29 FK`, `26 PK`, `19 UNIQUE`), 105 índices.
- **Seeds idempotentes (`seed_initial`):** 4 setores, 20 CBOs, 14 ramos, 4 desfechos, 32 campos setoriais, 30 indicadores e 26 vínculos iniciais sem duplicação em reexecuções.
- **Concorrência real:** Teste `test_simultaneous_first_attendance_same_cnpj_creates_single_empresa_and_two_attendances` (`TransactionTestCase` + `ThreadPoolExecutor`) validou criação única de `Empresa` e 2 `Atendimento`s em PostgreSQL real sem erro de unicidade.

## 2. Integração Backend ↔ Dashboards & Relatórios PDF
- **Fonte única (`IndicatorFacade`):** Dashboards (`sector/views.py`), API REST (`/api/v1/indicadores/*`), PDFs (`reports/facade.py`) e Assistente GAFIA (`ai_docs/tools/registry.py`) consomem o mesmo núcleo matemático.
- **Consistência verificada:** Cenário integrado (`Demo A Ltda`: SEBRAE `10/01/2026` → BP `R$ 20.000` `15/02/2026` → PAT `3 vagas` `20/03/2026`) produziu valores idênticos em `IndicatorFacade`, `GET /api/v1/indicadores-cruzados/`, `ToolRegistry` (`consultar_indicadores_cruzados`) e PDF (`ReportFacade.generate_cross_pdf`), com `IC-01 = 100%`, `IC-02 = 15 vagas / R$ 100 mil`, `IC-03 = 1 empresa`, `IC-04 = 100%`, mantendo invariância absoluta após inclusão de registro restrito do PROCON.

## 3. Integração Backend ↔ Ollama (`qwen2.5:1.5b` + `llama3.2:3b`)
- **Serviço local:** `http://127.0.0.1:11434` (`Ollama 0.40.16`), protegido por `BoundedSemaphore(1)` e executado fora de transações PostgreSQL (`transaction.atomic`).
- **Resiliência:** Quando o Ollama está indisponível, todos os módulos operacionais (login, usuários, empresas, atendimentos, indicadores, dashboards e PDFs) continuam operando integralmente, e o assistente aciona contingência determinística.

## 4. Integração Frontend ↔ Backend & Limitação E2E
- Todas as páginas HTML/JS consomem exclusivamente endpoints `/api/v1/*` com JWT `Bearer`, sem `innerHTML`/`eval` (`0` ocorrências encontradas).
- **Limitação registrada:** Automação visual interativa de navegador (Playwright / Chrome DevTools MCP) não foi executada neste ambiente por indisponibilidade do servidor MCP `chrome_devtools`. Fluxos ponta a ponta críticos foram validados via integração API REST + PostgreSQL + PDF + Ollama real.
