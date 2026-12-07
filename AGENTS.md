# AGENTS.md — Diretrizes Permanentes de Engenharia e Continuidade do SIGDEI

## 1. Identidade do Projeto
- **Sistema:** SIGDEI — Sistema de Gestão do Departamento de Desenvolvimento Econômico.
- **Equipe:** GAFIA (Giovana Jacobucci, Kael Vicente Dipres, Kaio Eduardo Bueno de Camargo, Sofia Camargo Nunes, Virna Karina Amaral Pereira).
- **Instituição / Curso / Disciplina:** Fundação Hermínio Ometto (FHO) · Sistemas de Informação · Projeto Interdisciplinar IV (6º B/2026).
- **Cliente Real:** Alexandre Dantas — Secretário do Departamento de Desenvolvimento Econômico da Prefeitura Municipal de Iracemápolis/SP.
- **ODS Alinhado:** ODS 9 — Indústria, Inovação e Infraestrutura (Agenda 2030 ONU).
- **Repositório Oficial Alvo:** `https://github.com/sofia-camargo/setor-publico-2.0` (remote `oficial` configurado; branch ativa de desenvolvimento: `feat/finalizacao-sigdei-piiv`).

---

## 2. Escopo Funcional Definitivo
O SIGDEI centraliza os registros de atendimentos de quatro setores municipais, calcula automaticamente indicadores setoriais e indicadores cruzados de fomento, disponibiliza painéis gráficos, relatórios em PDF e um assistente de IA exclusivo para consulta e interpretação de indicadores oficiais.

### 2.1 Setores Oficiais
1. **Banco do Povo (`BP`):** Microcrédito produtivo orientado; possui campos específicos configuráveis (`BP01`–`BP12`), indicadores setoriais (`BP-I1`–`BP-I9`) e participa dos indicadores cruzados de fomento (`IC-01`–`IC-04`).
2. **PAT (`PAT`):** Intermediação de mão de obra e vagas; possui campos específicos configuráveis (`PT01`–`PT11`), indicadores setoriais (`PT-I1`–`PT-I9`) e participa dos indicadores cruzados (`IC-02`–`IC-04`).
3. **SEBRAE Aqui (`SEBRAE`):** Orientação empresarial, formalização MEI e capacitação; possui campos específicos configuráveis (`SB01`–`SB09`), indicadores setoriais (`SB-I1`–`SB-I8`) e participa dos indicadores cruzados (`IC-01`, `IC-03`, `IC-04`).
4. **PROCON (`PROCON`):** Defesa do consumidor com **escopo reduzido** (revisão 18/11/2026): registra apenas Núcleo Comum, Tipo de Registro (`PC01`) e Desfecho, com sigilo estrito do CNPJ reclamado (`RNF17`, `RN22`). **Não possui indicadores setoriais próprios e não participa dos indicadores cruzados de fomento (`RN28`).**

### 2.2 Módulos Vigentes
1. **Autenticação e Usuários:** Login por matrícula/senha, primeiro acesso obrigatório (definição de nova senha + pergunta/resposta de segurança), alteração da própria senha, recuperação exclusiva via frase de segurança, CRUD de usuários pelo Secretário, busca/filtros e segregação por setor.
2. **Empresas:** Cadastro único por CNPJ (numérico ou alfanumérico conforme padrão Receita Federal `RNF19`), contendo exclusivamente **CNPJ, Razão Social e Ramo de Atividade**; busca automática e aviso de passagem por outros setores (`RF30`, `RF31`, `RF41`).
3. **Atendimentos:** Única entrada de dados de produção do sistema (`RF10`, `RN24`); formulário único dirigido por configuração (`RF39`), com Núcleo Comum (`Data`, `Colaborador`, `Setor`, `CNPJ da Empresa`, `Ramo de Atividade herdado`, `Desfecho`) + campos específicos do setor autenticado.
4. **Indicadores:** Catálogo oficial de indicadores setoriais e cruzados (`RF13`) calculados automaticamente a partir dos atendimentos via **Views SQL tipadas no PostgreSQL**, com seleção de exibição no painel por Gestor/Secretário (`RF11`, `RF12`).
5. **Dashboards:** Cards de resumo (`RF25`), gráficos automáticos por tipo de dado (barras para número, linha para tempo em minutos/dias, donut para porcentagem — `RN10`–`RN13`), tabelas detalhadas (`RF26`), evolução anual (`RF27`), filtros temporais/setoriais, atualização automática (`RF20`) e dashboard estratégico consolidado (`RF34`).
6. **Relatórios:** Exportação em PDF fiel à visão/período filtrado (`RF15`) e Relatório de Impacto Cruzado (`RF33`), respeitando RBAC e sigilo do PROCON (`RN22`).
7. **Assistente GAFIA (IA):** Assistente exclusivo de indicadores oficiais (`RF35`, `RF36`), orquestrado em Python, consultando apenas funções/views autorizadas do PostgreSQL via Ollama local (`qwen2.5:1.5b` e `llama3.2:3b`), com rastreabilidade de fonte/setor/período e auditoria persistida.

---

## 3. Tecnologias Obrigatórias
- **Backend:** Python 3.12+ (ambiente atual 3.14), Django 5.2, Django REST Framework, SimpleJWT, `bcrypt`, `psycopg` (PostgreSQL).
- **Banco de Dados Oficial:** **PostgreSQL 16** (`DB_NAME=sigdei`, `DB_USER=sigdei_app`, `127.0.0.1:5432`), sem fallback para SQLite, com `ValorCampoAtendimento` fortemente tipado, Constraints, Triggers, Índices e futuras Views SQL tipadas.
- **Frontend:** HTML5, CSS3 e JavaScript Vanilla (mantendo identidade visual, logo da Prefeitura de Iracemápolis, paleta e `Chart.js` — **proibido migrar para React, Vue ou Angular**).
- **Inteligência Artificial:** Ollama local (`http://127.0.0.1:11434`) com **`qwen2.5:1.5b`** (interpretação/seleção estruturada de funções) e **`llama3.2:3b`** (redação contextualizada), orquestrados diretamente em Python.
- **Sistema Operacional / Implantação:** Rede interna da Prefeitura (HTTPS), compatível com **Windows e Linux** (uso obrigatório de `pathlib.Path`, variáveis de ambiente e scripts para ambos os SOs).

---

## 4. Funcionalidades e Campos Definitivamente Removidos (Proibidos)
- **Módulos e Tecnologias Removidos:** Projetos (`projects`), Tarefas (`Tarefa`), Ofícios (`oficios`), Lançamento manual de valores agregados de indicadores (`Atividade` manual), Chat documental, RAG, Indexação documental (`gafia_docs.py` / `.local_index`), Busca semântica / similaridade de razão social (`RF32`/`RN20`), Embeddings (`nomic-embed-text`), Bancos vetoriais, LlamaIndex, APIs externas de LLM (OpenAI/Gemini), n8n (`deploy/n8n`), VPS, OAuth/2FA Google e Cadastro/consulta por CPF (`RNF16`) ou raiz de CNPJ (`US11`).
- **Campos Removidos:** `CEP` (`C09`), `Bairro`, `Número do endereço` (`C10` antigo) e `Duração genérica do atendimento` (mantendo-se normalmente os indicadores de tempo calculados por diferença entre datas específicas, como `BP07 - BP06`, `BP08 - BP06` e `PT11 - PT10`, além da carga horária `SB06` de cursos SEBRAE).
- **Regra Removida:** `RN26` (`visao_estrategica` individual concedida por administrador).

---

## 5. Perfis de Negócio e Regras Fundamentais
- **Perfis Oficiais de Negócio:**
  1. **`Secretário`:** Gerencia usuários (cadastra/exclui/inativa — `RN01`), visualiza todos os setores, configura dashboards de qualquer setor (`RF12`), acessa indicadores cruzados, relatórios estratégicos, Assistente de IA e histórico restrito do PROCON (`RNF17`).
  2. **`Gestor`:** Consulta usuários do próprio setor (`RF05`), registra atendimentos, visualiza e configura indicadores detalhados apenas do próprio setor (`RF11`, `RN15`), mas **acessa relatórios de impacto cruzado, dashboard consolidado e Assistente de IA** conforme `RN15` e `RN19` vigentes (sem expor dados individuais de outros setores ou CNPJ reclamado no PROCON).
  3. **`Colaborador`:** Registra atendimentos no seu setor, visualiza indicadores apenas do seu setor e consulta o histórico compartilhado autorizado de empresas por CNPJ (`RF41`). **Bloqueado (`HTTP 403`) no Assistente de IA e nos indicadores cruzados.**
- **Superusuário Técnico:** Separado dos perfis de negócio (apenas para bootstrap/manutenção administrativa técnica do Django, caso necessário).
- **Regras Inegociáveis:**
  - Senhas e respostas de segurança com hash criptográfico `bcrypt` (`RNF02`, `RN04`); política mínima de 6 caracteres com maiúscula, minúscula, número e especial (`RNF10`).
  - Nenhuma data de evento/atendimento pode ser futura (`data <= data_atual`, `RN09`).
  - Atendimento pertence imutavelmente ao setor e colaborador autenticados no ato do registro (`RN23`) — nunca aceitar `setor` livre enviado pelo cliente para usuários setoriais.
  - Exclusão de usuário com atendimentos vinculados deve realizar **inativação lógica** preservando a autoria histórica (`US06`).
  - Dashboard, Relatórios PDF e Assistente de IA consomem **a mesma fonte oficial de verdade** (Views SQL / Estratégias de Indicadores), sem duplicar fórmulas e sem cálculo matemático pela IA.

---

## 6. Diretrizes SOLID e Padrões de Projeto Selecionados
- **SOLID:** Responsabilidade única por camada (`SRP`), catálogo extensível de indicadores/validações (`OCP`), contratos formais com `Protocol`/`ABC` respeitados por todas as implementações (`LSP`, `ISP`) e injeção explícita de dependências/clientes para testabilidade (`DIP`).
- **Padrões Prioritários:**
  1. **Strategy:** Cálculo/consulta de indicadores (`IndicatorStrategy`), mapeamento automático tipo de dado → gráfico (`RN10`–`RN13`) e regras de visibilidade.
  2. **Factory (Simple Factory / Factory Method avaliado):** Instanciação de processadores de atendimento a partir do setor do usuário autenticado (`RN23`).
  3. **Template Method:** Fluxo padronizado, transacional e auditável de registro de atendimentos (15 etapas invariantes com ganchos setoriais).
  4. **Adapter:** Isolamento do cliente HTTP Ollama (`OllamaClient`, `QwenAdapter` como `IntentClassifier`, `LlamaAdapter` como `ResponseGenerator`).
  5. **Façade:** Orquestração limpa em `AssistantFacade`, `IndicatorFacade` e `ReportFacade`.
  6. **Observer:** Publicação pós-commit (`transaction.on_commit`) de eventos de domínio (`AttendanceRegistered`, `IndicatorConfigurationChanged`) para atualização de painéis (SSE/polling controlado) e telemetria — nunca substituindo auditoria transacional obrigatória.
- **Padrões Complementares:** **Composite** (validação declarativa e condicional de campos configuráveis sem `eval`), **Builder** (montagem estruturada de relatórios PDF complexos) e **Decorator** (auditoria, medição de latência `RNF14` e tratamento padronizado de falhas na IA).

---

## 7. Restrições de Segurança e LGPD
- **Zero SQL por IA:** LLMs jamais recebem credenciais, conexão de banco ou permissão para gerar SQL arbitrário; operam apenas via *function calling* sobre um registro fechado de funções/views parametrizadas.
- **Sigilo PROCON na Fonte (`RNF17`, `RN22`, `RN28`):** Views cruzadas e payloads de IA nunca expõem CNPJ ou razão social de fornecedores reclamados no PROCON; no histórico por CNPJ (`RF41`), registros do PROCON são filtrados no backend para aparecer apenas ao próprio PROCON e ao Secretário.
- **Minimização de Dados:** Sem CPF, sem endereço/CEP/bairro, sem gravação de senhas em logs ou comandos.

---

## 8. Hierarquia Documental Obrigatória
Em qualquer divergência entre artefatos, aplicar estritamente esta ordem de precedência:
1. Decisões definitivas do prompt de engenharia (`docs/ESCOPO_DEFINITIVO.md` e `docs/DECISOES_TECNICAS.md`);
2. Revisão do template `Template_4_entrega_rev18-11.docx` (18/11/2026), desconsiderando trechos riscados;
3. Requisitos Funcionais vigentes (`RF01`–`RF31`, `RF33`–`RF41`);
4. Requisitos Não Funcionais vigentes (`RNF01`–`RNF15`, `RNF17`–`RNF19`);
5. Regras de Negócio vigentes (`RN01`–`RN19`, `RN21`–`RN25`, `RN27`–`RN28`);
6. Modelagem de dados atualizada;
7. Tabelas de campos e indicadores vigentes;
8. Histórias de usuário vigentes;
9. Diagramas UML;
10. Documentação de gerenciamento (`docs/`);
11. `README.md` e código legado.

---

## 9. Procedimento de Continuidade entre Sessões
O desenvolvimento está dividido em **9 Partes sequenciais** (`docs/PLANO_IMPLEMENTACAO.md`):
1. Ao iniciar qualquer nova sessão/etapa, leia primeiro:
   - `AGENTS.md`
   - `docs/PROGRESSO_DESENVOLVIMENTO.md`
   - `docs/PENDENCIAS_DECISAO.md`
   - `docs/PLANO_IMPLEMENTACAO.md`
2. Não avance para etapas posteriores sem solicitação explícita do usuário.
3. Preserve a documentação acadêmica histórica em `sistema/docs/` e `origem/`.
4. Não execute operações Git destrutivas (`reset --hard`, `push --force`, exclusão de branches) nem push/merge automáticos sem autorização.
5. Ao concluir cada etapa, atualize `docs/PROGRESSO_DESENVOLVIMENTO.md` e `docs/MATRIZ_RASTREABILIDADE.md` e execute a suíte de testes correspondente.


---

## Atualização da Parte 3 (24/11/2026)

- Autenticação JWT (`CustomJWTAuthentication`), rotação de *refresh token*, revogação via `token_version` e sessões persistidas em `sessoes_usuario` estão ativas e testadas em PostgreSQL.
- Permissão global `IsFirstAccessCompleted` bloqueia rotas de negócio enquanto `primeiro_acesso = True`.
- Políticas **Strategy** (`users/policies/authorization.py`, `sector_scope.py`, `procon_access.py`) garantem os 3 perfis oficiais (`Secretário`, `Gestor`, `Colaborador`) e isolamento do `PROCON`.
- Comando oficial de criação do primeiro usuário: `python sistema/backend/manage.py bootstrap_secretario`.


---

## Atualização da Parte 4 (24/11/2026)

- Cadastro centralizado de `Empresa` (CNPJ numérico/alfanumérico `14` chars com `UNIQUE` e proteção concorrente em `CompanyService`).
- Registro transacional de `Atendimento` via `AttendanceProcessorFactory` + `BaseAttendanceProcessor` (**Template Method**) + `DynamicFieldValidator` (**Composite**) + `SectorValidationStrategy` (**Strategy**) + `DomainEventBus` (**Observer** pós-commit).
- `SB09` é calculado automaticamente no backend dentro da transação (excluindo `PROCON`).
- Registros do `PROCON` operam em escopo reduzido (`PC01` + núcleo comum) e são excluídos no banco antes de montar históricos, avisos e contagens para usuários sem autorização.
- Consulte `docs/CAMPOS_SETORIAIS.md` e `docs/EMPRESAS_ATENDIMENTOS.md`.


---

## Atualização da Parte 5 (24/11/2026)

- Fonte única oficial de indicadores: `sector/indicators/facade.py` (`IndicatorFacade`) consumindo exclusivamente as Views SQL PostgreSQL (`vw_ind_bp_base`, `vw_ind_pat_base`, `vw_ind_sebrae_base`, `vw_ind_fomento_eventos`) via consultas parametrizadas em `PostgresIndicatorQueryPort`.
- PROCON não possui indicadores setoriais próprios e é excluído na origem de `vw_ind_fomento_eventos` (`RN28`).
- Consulte `docs/DICIONARIO_INDICADORES.md` e `docs/VIEWS_POSTGRESQL.md`.


---

## Atualização da Parte 6 (24/11/2026)

- Frontend consome exclusivamente `IndicatorFacade` e `ReportFacade`, usando `Chart.js` local (`assets/vendor/chart.umd.min.js`), `ChartLibraryAdapter` (**Adapter**) e `ChartStrategy` (**Strategy**).
- Exportação PDF oficial implementada no backend Python (`sistema/backend/reports/`) com **ReportLab** (`SectorReportBuilder`, `CrossIndicatorsReportBuilder`, `ReportDirector`, `ReportFacade`), mantendo consistência por `snapshot_hash` e auditoria em `AuditoriaSeguranca`.
- Consulte `docs/FRONTEND_DASHBOARDS.md` e `docs/RELATORIOS_PDF.md`.
