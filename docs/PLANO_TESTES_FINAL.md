# Plano de Testes Final — SIGDEI (Parte 8)

## 1. Estratégia e Níveis de Teste
- **Unitários:** Validadores de senha, CNPJ numérico/alfanumérico, regras setoriais (Composite), estratégias de indicadores (Strategy), validadores e fallback de IA.
- **Integração e Banco (PostgreSQL 16):** Migrations completas em banco limpo (`test_sigdei`), seeds idempotentes (`seed_initial`), constraints (`CHECK`, `UNIQUE`, `FK PROTECT`), views SQL (`vw_ind_*`), transações e rollback (`on_commit()`).
- **API REST (DRF):** Autenticação JWT, primeiro acesso, recuperação de senha em 3 etapas, matriz completa de permissões (Secretário, Gestor/Colaborador × 4 setores, inativo, anônimo), IDOR, idempotência (`Idempotency-Key`), exportação PDF (`reports`) e endpoints `/assistente/*`.
- **Concorrência Real:** Dois atendimentos simultâneos para o mesmo CNPJ inédito em PostgreSQL real (`ThreadPoolExecutor` + `TransactionTestCase`).
- **Inteligência Artificial Real (`Ollama`):** Avaliação real de `qwen2.5:1.5b` (roteador JSON) e `llama3.2:3b` (gerador PT-BR), dataset independente (`dataset_v2_parte8.json`), prompt injection, prevenção de alucinações, memória conversacional, previsão estatística (`projetar_tendencia_indicador`), pergunta geral (`PERGUNTA_GERAL`) e fallback determinístico offline.
- **Frontend e Acessibilidade:** Auditoria estática XSS (`innerHTML`/`eval`), semântica HTML, responsividade (`@media`) e foco visível (`:focus-visible`). Limitação registrada: automação visual em navegador não executada por indisponibilidade do servidor MCP `chrome_devtools` neste ambiente.

## 2. Ambiente Isolado
- Banco PostgreSQL exclusivo de testes (`test_sigdei`), criado e destruído automaticamente pelo Django `TestCase`/`TransactionTestCase` e pelo script de avaliação IA (`setup_databases`/`teardown_databases`), sem tocar o banco `sigdei` nem dados reais de cidadãos/empresas.

## 3. Critérios de Aprovação
- Zero defeitos `P0` abertos;
- Zero defeitos `P1` abertos no escopo obrigatório;
- 100% dos testes determinísticos aprovados em PostgreSQL real após última edição;
- Consistência matemática exata entre PostgreSQL views, `IndicatorFacade`, REST API, PDF e `ToolRegistry`;
- `manage.py check` e `manage.py makemigrations --check --dry-run` sem pendências.
