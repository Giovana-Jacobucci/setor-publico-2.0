# RELATÓRIO DE TESTES DA FUNDAÇÃO TÉCNICA — SIGDEI (PARTE 2)

> **Data da Execução:** 23/11/2026  
> **Etapa Avaliada:** Parte 2 — Fundação Técnica, PostgreSQL e Modelagem de Dados  
> **Resultado Global:** **23 de 23 testes aprovados (`OK`) em banco PostgreSQL 16 real (`test_sigdei`) — Zero falhas, zero bloqueios.**

---

## 1. Ambiente Real Utilizado

| Componente | Especificação Verificada |
| --- | --- |
| **Sistema Operacional** | Windows 10/11 x64 (`win32` / PowerShell) |
| **Versão do Python** | `Python 3.14.10` (`.venv` isolado; código compatível com Python `3.11+` / `3.12+`) |
| **Versão do pip** | `pip 26.1.1` |
| **Versão do Django / DRF / SimpleJWT** | `Django 5.2.18` · `djangorestframework 3.18.3` · `djangorestframework-simplejwt 5.5.1` |
| **Driver PostgreSQL e Segurança** | `psycopg 3.3.9` (`psycopg-binary 3.3.9`) · `bcrypt 5.0.0` · `python-dotenv 1.2.4` |
| **Versão do PostgreSQL** | `PostgreSQL 16.16, compiled by Visual C++ build 1944, 64-bit` |
| **Instância / Banco Testado** | `127.0.0.1:5432` · Banco principal: `sigdei` (`UTF8`, `America/Sao_Paulo`) · Role: `sigdei_app` · Banco de testes: `test_sigdei` |

---

## 2. Comandos Executados

```powershell
# 1. Provisionamento idempotente do banco sigdei e role sigdei_app
.\.venv\Scripts\python.exe scripts\setup_postgres.py

# 2. Verificações obrigatórias de integridade do Django e das Migrations
.\.venv\Scripts\python.exe sistema\backend\manage.py check
.\.venv\Scripts\python.exe sistema\backend\manage.py makemigrations --check --dry-run
.\.venv\Scripts\python.exe sistema\backend\manage.py migrate --plan
.\.venv\Scripts\python.exe sistema\backend\manage.py migrate
.\.venv\Scripts\python.exe sistema\backend\manage.py showmigrations

# 3. Execução dupla de seed_initial para comprovação de idempotência
.\.venv\Scripts\python.exe sistema\backend\manage.py seed_initial
.\.venv\Scripts\python.exe sistema\backend\manage.py seed_initial

# 4. Execução integral da suíte automatizada em PostgreSQL real
.\.venv\Scripts\python.exe sistema\backend\manage.py test users sector ai_docs -v 2
```

---

## 3. Resumo Quantitativo dos Testes

- **Total de testes executados:** `23`
- **Testes aprovados:** `23` (`100%`)
- **Testes reprovados:** `0`
- **Testes bloqueados:** `0`
- **Tempo total de execução no PostgreSQL:** `5.067s`

---

## 4. Detalhamento dos Casos de Teste Executados

### 4.1 Configuração e Variáveis de Ambiente (`users.tests.EnvironmentConfigurationTest`)
1. `test_active_database_connection_is_postgresql` — **Aprovado:** confirma `connection.vendor == 'postgresql'` e motor `django.db.backends.postgresql`.
2. `test_valid_environment_parses_correctly` — **Aprovado:** valida interpretação de `.env` (`DB_*`, `DJANGO_*`, `OLLAMA_*`).
3. `test_sqlite_engine_is_explicitly_rejected_without_fallback` — **Aprovado:** confirma lançamento de `ImproperlyConfigured` sem fallback para SQLite.
4. `test_missing_db_password_raises_clear_error` — **Aprovado:** confirma erro claro quando `DB_PASSWORD` está ausente.
5. `test_production_rejects_missing_secret_key` — **Aprovado:** bloqueia `DJANGO_DEBUG=0` sem `DJANGO_SECRET_KEY` segura.
6. `test_production_rejects_wildcard_allowed_hosts_and_cors` — **Aprovado:** bloqueia `ALLOWED_HOSTS=*` e `CORS=*` em modo não-debug.
7. `test_production_rejects_postgres_superuser_as_app_account` — **Aprovado:** bloqueia uso de `DB_USER=postgres` em produção.

### 4.2 Usuários e Perfis Vigentes (`users.tests.UsersFoundationModelTest`)
8. `test_removed_fields_do_not_exist_on_users_model` — **Aprovado:** confirma ausência de `visao_estrategica` e `HistoricoSenhas`.
9. `test_creates_valid_profiles_and_enforces_unique_matricula` — **Aprovado:** testa criação de `Secretário` e `Gestor` e unicidade de `matricula`.
10. `test_rejects_legacy_administrador_profile_and_sectorless_collaborator` — **Aprovado:** recusa perfil `'Administrador'` e colaborador sem setor.
11. `test_bootstrap_creates_first_secretario_and_refuses_second` — **Aprovado:** valida criação do primeiro `Secretário` com hash `bcrypt` e bloqueio de segunda execução.

### 4.3 Banco PostgreSQL, Migrations e Remoção de Módulos (`sector.tests.FoundationDatabaseAndMigrationsTest`)
12. `test_postgresql_real_backend_and_no_pending_migrations` — **Aprovado:** confirma `makemigrations --check --dry-run` sem pendências.
13. `test_expected_tables_exist_and_removed_tables_are_absent` — **Aprovado:** confirma criação das 10 tabelas oficiais e ausência de `atividades`, `historico_senhas`, `projetos`, `tarefas` e `oficios`.
14. `test_removed_apps_and_removed_fields_are_absent` — **Aprovado:** confirma ausência dos apps `projects`/`oficios` e dos campos `cep`, `bairro`, `numero`, `duracao`, `cpf`.
15. `test_obsolete_routes_are_not_registered` — **Aprovado:** confirma `Resolver404` para `/api/v1/projetos/`, `/api/v1/tarefas/`, `/api/v1/oficios/`, `/api/v1/atividades/`, `/api/v1/documentos/*`, `/api/v1/analise-ia/*` e `/api/v1/dashboard/perguntar/`.

### 4.4 Seeds, Setores, Campos Dinâmicos e Catálogo (`sector.tests.SeedsAndCatalogFoundationTest`)
16. `test_seed_initial_is_idempotent_and_populates_official_structures` — **Aprovado:** executa `seed_initial` duas vezes seguidas comprovando zero duplicação (`4` setores, `20` ocupações CBO, `32` campos setoriais, `30` indicadores com `view_implementada=False`, `26` configurações de painel setorial, escopo reduzido do `PROCON` apenas com `PC01` e mapeamento de gráficos `RN10`–`RN13`).
17. `test_procon_cannot_receive_sectoral_indicators` — **Aprovado:** impede criação de indicador setorial vinculado ao `PROCON`.

### 4.5 Empresas, Atendimentos, Composite, Valores Específicos e Auditoria (`sector.tests.EmpresaAndAttendanceIntegrityTest`)
18. `test_empresa_preserves_leading_zeros_and_accepts_numeric_and_alphanumeric_cnpj` — **Aprovado:** valida CNPJ numérico com zeros à esquerda (`00...`), CNPJ alfanumérico (`12ABC34501DE`), máscara formatada de 18 caracteres normalizada para 14, unicidade, bloqueio de DV inválido e domínio fechado `C10`.
19. `test_atendimento_referential_integrity_protect_and_date_validation` — **Aprovado:** comprova `ProtectedError` ao tentar excluir usuário ou empresa com atendimento, imutabilidade de `setor`/`empresa`/`colaborador` (`RN23`) e rejeição de data futura (`RN09`).
20. `test_composite_declarative_rules_and_typed_specific_values` — **Aprovado:** valida árvore **Composite** (`all`/`LeafConditionSpec`), bloqueio de chaves inseguras (`eval`), tipagem `TEXT`/`NUMERIC(14,2)`/`DATE` em `ValorCampoAtendimento`, prevenção de duplicidade `(atendimento, campo)` e bloqueio — inclusive via `INSERT` SQL direto — pela trigger PostgreSQL `trg_enforce_valor_campo_mesmo_setor`.
21. `test_audit_table_persists_structured_metadata` — **Aprovado:** valida gravação estruturada em `auditoria_consultas_ia`.

### 4.6 Preparação de Utilitários `ai_docs` (`ai_docs.tests.AiDocsFoundationPreparationTest`)
22. `test_parse_period_accepts_valid_dates_and_rejects_future_or_inverted_dates` — **Aprovado**.
23. `test_prepared_ollama_metadata_reflects_configured_models_without_active_execution` — **Aprovado**.

---

## 5. Erros Encontrados e Corrigidos Durante a Etapa

1. **Expressão booleana em `CheckConstraint` do Django 5.2 (`ck_valor_campo_exatamente_uma_coluna`):**
   - *Causa:* A comparação Python `Case(...) + ... == 1` era avaliada por `Combinable.__eq__` como `bool` antes da construção da expressão SQL.
   - *Correção:* Substituída por disjunção explícita de objetos `Q(...)` cobrindo os 6 casos mutuamente exclusivos das colunas tipadas de `ValorCampoAtendimento`.
2. **Ordem de normalização do CNPJ formatado em `Empresa.full_clean()`:**
   - *Causa:* Na 1ª rodada da suíte (`22/23 OK`), `Empresa.objects.create(cnpj="00.123.456/0001-XX")` acionava `MaxLengthValidator(14)` em `clean_fields()` antes que `clean()` removesse a pontuação (18 → 14 caracteres).
   - *Correção:* Adicionado `clean_fields()` em `Empresa` aplicando `normalize_cnpj()` antes da validação de comprimento máximo. Na reexecução imediata, todos os `23/23` testes passaram.

---

## 6. Evidências Reais Extraídas do PostgreSQL (`sigdei`)

- **Verificações Django:**
  - `manage.py check`: `System check identified no issues (0 silenced).`
  - `manage.py makemigrations --check --dry-run`: `No changes detected`
- **Idempotência de `seed_initial`:**
  - 1ª execução: `4` setores criados, `20` CBOs criados, `32` campos criados, `30` indicadores criados, `26` vínculos de painel criados.
  - 2ª execução consecutiva: `0` criados, `0` atualizados, `26` configurações existentes preservadas.
- **Introspecção `pg_tables` / `pg_constraint`:**
  - `10` tabelas de domínio criadas no schema `public` (`setores`, `usuarios`, `ocupacoes_cbo`, `empresas`, `atendimentos`, `campos_setor`, `valores_campos_atendimento`, `indicadores`, `configuracoes_indicadores_setor`, `auditoria_consultas_ia`) e **`58` constraints ativas** (`PRIMARY KEY`, `FOREIGN KEY`, `UNIQUE` e `CHECK`), além da trigger PL/pgSQL `trg_enforce_valor_campo_mesmo_setor`.


---

# RELATÓRIO DE TESTES — PARTE 3 (AUTENTICAÇÃO, USUÁRIOS, PERMISSÕES E SEGURANÇA)

> **Data da Execução:** 24/11/2026  
> **Etapa Avaliada:** Parte 3 — Autenticação, Usuários, Permissões e Segurança  
> **Resultado Global:** **46 de 46 testes aprovados (`OK`) em PostgreSQL 16 real (`test_sigdei`) — Zero falhas, zero bloqueios.**

## 1. Comando Executado e Resultado

```powershell
.\.venv\Scripts\python.exe sistema\backend\manage.py test users sector ai_docs -v 2
```

- **Total de testes executados:** `46` (`23` da fundação Parte 2 + `23` novos/expandidos da Parte 3 em `users/tests/`)
- **Aprovados:** `46` (`100%`)
- **Reprovados / Erros:** `0`
- **Tempo de execução no PostgreSQL (`test_sigdei`):** `88.944s`

## 2. Cobertura dos Testes da Parte 3 (`users/tests/`)

1. **`test_authentication.py` (`AuthenticationTests` + `EnvironmentConfigurationTest`):**
   - Validação de token JWT válido, adulterado e expirado;
   - Mensagem genérica em falhas de login sem enumeração de usuário;
   - Preservação de zeros à esquerda na matrícula e omissão de hashes no JSON;
   - *Rate limiting* com bloqueio temporário (`429 Too Many Requests`).
2. **`test_sessions.py` (`SessionManagementTests`):**
   - Rotação de *refresh token* e revogação do token anterior;
   - Rejeição de *refresh token* expirado;
   - Logout revogando *refresh token* e logout global invalidando *access tokens* via `token_version`.
3. **`test_password_validation.py` (`PasswordPolicyCompositeTests`):**
   - Validação dos critérios da política **Composite** (tamanho mínimo, maiúscula, minúscula, dígito, especial, ausência da matrícula);
   - Normalização consistente de resposta de segurança.
4. **`test_first_access.py` (`FirstAccessTests`):**
   - Bloqueio de endpoints de negócio enquanto `primeiro_acesso = True` (`IsFirstAccessCompleted`);
   - Proibição de reutilizar a senha provisória inicial;
   - Conclusão do primeiro acesso com hash da resposta de segurança, invalidação de token antigo e liberação do sistema.
5. **`test_password_recovery.py` (`PasswordRecoveryAndChangeTests`):**
   - Fluxo completo em 3 etapas (`pergunta` → `verificar` → `redefinir`), uso único do token e revogação de sessões anteriores;
   - Rejeição de token expirado ou adulterado;
   - *Rate limiting* contra força bruta na resposta de segurança;
   - Alteração de senha autenticada revogando sessões anteriores.
6. **`test_user_management.py` (`UserManagementTests`):**
   - Cadastro pelo `Secretário` e rejeição de injeção de atributos privilegiados;
   - Bloqueio de criação/exclusão para `Gestor` e `Colaborador` (`403`);
   - Pesquisa por nome/matrícula, filtro por setor/ativo e paginação por perfil;
   - Impedimento de autoexclusão e exclusão do último `Secretário` ativo;
   - Desativação lógica preservando autoria de atendimentos e bloqueando login.
7. **`test_permissions.py` & `test_sector_scope.py`:**
   - Matriz de permissões para `Secretário`, `Gestor` e `Colaborador`;
   - Rejeição de perfil legado `Administrador` e flag `is_superuser`;
   - Prevenção de IDOR horizontal/vertical em `/usuarios/<id>/` e `/setores/<id>/`;
   - Isolamento de registros nominais do `PROCON`.

## 3. Verificação HTTP Ponta a Ponta (Servidores Reais)

- Executado teste HTTP ao vivo contra `http://127.0.0.1:5500` (páginas estáticas HTML/JS) e `http://127.0.0.1:8000/api/v1/` conectado ao PostgreSQL `sigdei`, validando carregamento de todas as páginas, login inválido (`401`), login válido com `primeiro_acesso=True`, bloqueio de `/usuarios/` (`403`), conclusão de primeiro acesso, listagem, *refresh*, recuperação em 3 etapas, novo login e logout global (`LIVE_HTTP_E2E_OK`).
- *Observação de ambiente:* A automação visual via navegador Chrome (`chrome_devtools` MCP) não pôde ser executada porque o servidor MCP `chrome_devtools` não está disponível neste ambiente.


---

# RELATÓRIO DE TESTES — PARTE 4 (EMPRESAS, CNPJ, ATENDIMENTOS E REGRAS SETORIAIS)

> **Data da Execução:** 24/11/2026  
> **Etapa Avaliada:** Parte 4 — Empresas, CNPJ, Atendimentos e Regras Setoriais  
> **Resultado Global:** **62 de 62 testes aprovados (`OK`) em PostgreSQL 16 real (`test_sigdei`) — Zero falhas, zero erros.**

## 1. Comando Executado e Resultado

```powershell
.\.venv\Scripts\python.exe sistema\backend\manage.py test users sector ai_docs -v 2
```

- **Total de testes executados:** `62` (`46` das Partes 2 e 3 + `16` novos da Parte 4 em `sector/tests/`)
- **Aprovados:** `62` (`100%`)
- **Reprovados / Erros:** `0`
- **Tempo de execução no PostgreSQL (`test_sigdei`):** `115.864s`

## 2. Cobertura dos Testes da Parte 4 (`sector/tests/`)

1. **`test_cnpj.py` (`CNPJValidationTests`):** vetores independentes numéricos, com zeros à esquerda, alfanumérico oficial da Receita Federal (`12ABC34501DE35`), rejeição de DVs inválidos, sequências repetidas, comprimento e caracteres inválidos.
2. **`test_companies.py` (`CompanyAndConcurrencyTests`):** consulta de CNPJ inexistente/existente, proteção de sigilo do PROCON e teste real de concorrência com threads criando apenas 1 `Empresa` e 2 `Atendimento`s válidos.
3. **`test_dynamic_fields.py` (`DynamicFieldsAndConfigTests`):** configuração pelo backend (`GET /api/v1/atendimentos/configuracao/`), bloqueio de spoofing setorial, rejeição de campos alheios, preservação de `0`/`False` e adição dinâmica de campo configurável sem alteração de código (`RF39`).
4. **`test_banco_povo.py` (`BancoPovoAttendanceTests`):** etapas `Liberada` e `Indeferida`, valores monetários brasileiros (`Decimal`), `BP03 <= BP02`, ordem cronológica `BP06 <= BP07 <= BP08`, `BP12` em 3 estados (`Não sabe`).
5. **`test_pat.py` (`PATAttendanceTests`):** `Captação de vaga`, `Encaminhamento a vaga` (`PT09`, `PT11`), `Orientação à empresa` e referência `OcupacaoCBO`.
6. **`test_sebrae.py` (`SebraeAttendanceTests`):** `SB01..SB07`, cálculo automático de `SB09` no backend (excluindo `PROCON`) e bloqueio contra envio manual de `SB09`.
7. **`test_procon.py` (`ProconScopeAndSecrecyTests`):** escopo reduzido (`PC01`) e isolamento completo contra listagem, detalhamento, histórico e empresa para outros setores.
8. **`test_company_history.py` (`CompanyHistoryAndPermissionsTests`):** histórico compartilhado (`RF41`), aviso `RF31` sem citar PROCON, projeção sem campos específicos alheios e bloqueio sem autenticação (`401`).
9. **`test_transactions_and_events.py` (`TransactionsAndObserverTests`):** idempotência (`Idempotency-Key`), rollback completo sem órfãos, auditoria obrigatória e publicação de `AttendanceRegistered` apenas após commit (`Observer`).


---

# RELATÓRIO DE TESTES — PARTE 5 (INDICADORES SETORIAIS, CRUZADOS E VIEWS POSTGRESQL)

> **Data da Execução:** 24/11/2026  
> **Etapa Avaliada:** Parte 5 — Indicadores Setoriais, Indicadores Cruzados e Views PostgreSQL  
> **Resultado Global:** **69 de 69 testes aprovados (`OK`) em PostgreSQL 16 real (`test_sigdei`) — Zero falhas, zero erros.**

## 1. Comando Executado e Resultado

```powershell
.\.venv\Scripts\python.exe sistema\backend\manage.py test users sector ai_docs -v 2
```

- **Total de testes executados:** `69` (`62` das Partes 2–4 + `7` novos testes matemáticos/integração da Parte 5)
- **Aprovados:** `69` (`100%`)
- **Reprovados / Erros:** `0`
- **Tempo de execução no PostgreSQL (`test_sigdei`):** `130.753s`

## 2. Cobertura dos Testes da Parte 5 (`sector/tests/`)

1. **`test_banco_povo_indicators.py`:** validação matemática independente de `BP-I1` a `BP-I9`, diferenciação entre `Liberada` e `Aprovada`, `BP-I3` marcado como `PROVISORIO`, `BP-I8` e `BP-I9` por ramo, além de `NAO_CALCULAVEL` para denominador zero.
2. **`test_pat_indicators.py`:** validação independente de `PT-I1` a `PT-I9`, exclusão de orientações em `PT-I8`, tratamento de `PT-I5` (`NAO_CALCULAVEL` sem `PT10`+`PT11` no registro), ranking CBO `PT-I6` e perfil salarial `PT-I9`.
3. **`test_sebrae_indicators.py`:** validação independente de `SB-I1` a `SB-I8`, preservação de nota `0.00` válida e exclusão de `NULL` em `SB-I7`, conversão de minutos para horas em `SB-I4` e taxa de retorno `SB-I8`.
4. **`test_cross_indicators.py`:** validação de `IC-01` (`BP08 > C01_SEBRAE`), `IC-02` (`EXISTS` evitando multiplicação cartesiana de vagas por múltiplos créditos), `IC-03` (jornada cronológica estrita), `IC-04` (exclusão do `PROCON`, `exatamente_1_setor`, `exatamente_2_setores`, `tres_setores`) e detalhamento de trilhas (`RF34`).
5. **`test_indicator_services_and_permissions.py`:** comprovação das 4 Views em `information_schema.views`, recomputação ponderada em evolução mensal (`25000.00` vs média simples `20000.00`), comparação de períodos (inclusive com Período A zerado), configuração `RF11`/`RF12` e matriz de permissões por perfil.


---

# RELATÓRIO DE TESTES — PARTE 6 (FRONTEND, DASHBOARDS, GRÁFICOS E RELATÓRIOS PDF)

> **Data da Execução:** 24/11/2026  
> **Etapa Avaliada:** Parte 6 — Frontend, Dashboards, Gráficos e Relatórios PDF  
> **Resultado Global:** **71 de 71 testes aprovados (`OK`) em PostgreSQL 16 real (`test_sigdei`) — Zero falhas, zero erros.**

## 1. Comando Executado e Resultado

```powershell
.\.venv\Scripts\python.exe sistema\backend\manage.py test users sector reports ai_docs -v 2
```

- **Total de testes executados:** `71` (`69` das Partes 2–5 + `2` novos testes completos em `reports/tests.py`)
- **Aprovados:** `71` (`100%`)
- **Reprovados / Erros:** `0`
- **Tempo de execução no PostgreSQL (`test_sigdei`):** `142.314s`

## 2. Cobertura dos Testes da Parte 6 (`reports/tests.py`)

1. **`test_sector_and_cross_pdf_generation_consistency_and_audit`:** valida geração real de PDF setorial e estratégico via **ReportLab** (`Content-Type: application/pdf`, assinatura `%PDF-`, `Content-Disposition`, `X-SIGDEI-Snapshot-Hash` idêntico ao JSON da `IndicatorFacade`) e auditoria em `AuditoriaSeguranca`.
2. **`test_report_permissions_and_version_bump_after_attendance`:** valida bloqueio `403` para `Colaborador` em relatórios cruzados, `403` para `Gestor` de outro setor, `401` sem token, e incremento imediato de `versao_dados` em `/api/v1/indicadores/versao/` após novo atendimento para atualização automática (`RF20`).
- *Observação de ambiente:* A automação visual no Chrome (`chrome_devtools` MCP) não está disponível neste ambiente.


---

# RELATÓRIO DE TESTES — PARTE 7 E PARTE 8 (AUDITORIA INTEGRADA E IA REAL)

- **Suíte automatizada completa em PostgreSQL 16 (`test_sigdei`):** `79` testes (`users`, `sector`, `reports`, `ai_docs`, incluindo `test_parte8_audit.py` com concorrência real em `TransactionTestCase`).
- **Avaliação real com Ollama `0.40.16` (`qwen2.5:1.5b` + `llama3.2:3b`):** 22 cenários independentes (`dataset_v2_parte8.json`), evidência completa em [ollama_evaluation_parte8.json](file:///c:/Users/GiovanaJacobucciNano/Desktop/gafia/gafia/docs/evidencias/ollama_evaluation_parte8.json), com 3/3 bloqueios adversariais em 11–12 ms e mediana global de `28,85 s` em CPU.
- **Cobertura por linha (`trace.Trace`):** `4027/10722` (`37,6%`) — detalhes e ressalvas registrados em [RELATORIO_QUALIDADE_SOFTWARE.md](file:///c:/Users/GiovanaJacobucciNano/Desktop/gafia/gafia/docs/RELATORIO_QUALIDADE_SOFTWARE.md).
