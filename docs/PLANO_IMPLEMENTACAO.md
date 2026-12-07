# PLANO DE IMPLEMENTAÇÃO POR ETAPAS — SIGDEI (PARTES 1 A 9)

> **Versão:** 1.0  
> **Data:** 23/11/2026  
> **Estratégia de Execução:** Evolução incremental sobre o código existente em 9 etapas sequenciais, preservando o trabalho da equipe GAFIA, eliminando código fora do escopo vigente e garantindo banco PostgreSQL, princípios SOLID, padrões de projeto GoF justificáveis e suíte completa de testes automatizados.

---

## Visão Geral do Cronograma Técnico de Engenharia

```
Parte 1 [CONCLUÍDA] ──► Contextualização, Auditoria, Escopo, Arquitetura, SOLID/GoF e Rastreabilidade
Parte 2 [CONCLUÍDA] ──► Saneamento de Legado + PostgreSQL 16 (sigdei) + Modelagem Oficial + Migrations + Seeds + Testes
Parte 3 [PRÓXIMA]   ──► Autenticação, Perfis Oficiais (Secretário/Gestor/Colaborador), Primeiro Acesso, RBAC e US06
Parte 4             ──► Empresas (CNPJ RNF19) + Atendimentos Dinâmicos (Template Method, Factory, Composite, Observer) + RF41
Parte 5             ──► Catálogo Oficial (RF13) + Views SQL PostgreSQL (26 Setoriais + IC-01..04) + Strategy/Facade
Parte 6             ──► Frontend Aprimorado + Dashboards Automáticos (RN10–13, RF20, RF27) + Relatórios PDF (Builder)
Parte 7             ──► Assistente GAFIA (Ollama qwen2.5:1.5b + llama3.2:3b, Adapters, Function Calling Fechado, Auditoria RF36)
Parte 8             ──► Qualidade Integral: Testes Unitários, Integração PostgreSQL, IA Real, Navegador, Segurança e Revisão SOLID
Parte 9             ──► Preparação de Produção LAN (Windows/Linux, HTTPS, Backup PostgreSQL, UML Final Sincronizado, Postman e Demo)
```

---

## PARTE 1 — Contextualização, Auditoria e Arquitetura de Software
- **Status:** **Concluída** (23/11/2026).
- **Entregáveis Gerados:**
  - `AGENTS.md` e os 9 documentos arquiteturais em `docs/` (`ESCOPO_DEFINITIVO.md`, `AUDITORIA_CODIGO.md`, `ARQUITETURA_SOFTWARE.md`, `PADROES_PROJETO_SOLID.md`, `PLANO_IMPLEMENTACAO.md`, `MATRIZ_RASTREABILIDADE.md`, `PROGRESSO_DESENVOLVIMENTO.md`, `PENDENCIAS_DECISAO.md`, `DECISOES_TECNICAS.md`).
- **Critério de Conclusão Atingido:** Nenhuma alteração funcional prematura realizada no código-fonte; conflitos documentais auditados e resolvidos pela hierarquia oficial.

---

## PARTE 2 — Fundação Técnica, Saneamento e Banco de Dados PostgreSQL
- **Objetivo:** Estabelecer a infraestrutura limpa em Python/Django conectada oficialmente ao **PostgreSQL criado do zero**, removendo módulos obsoletos da aplicação ativa (preservando documentação acadêmica) e implantando toda a modelagem relacional atualizada.
- **Pré-requisitos:** Instância PostgreSQL acessível localmente (ver `PEND-01` em `docs/PENDENCIAS_DECISAO.md`).
- **Ações Técnicas Planejadas:**
  1. **Saneamento de Apps e Dependências Obsoletas:**
     - Desacoplar e remover da aplicação ativa os apps `projects` (Projetos/Tarefas), `oficios` (Ofícios), `ai_docs` legado (RAG/LlamaIndex/indexação documental), `gafia_docs.py`, `deploy/n8n` e o modelo `Atividade` manual.
     - Limpar `requirements.txt` removendo `llama-index-*` e bibliotecas órfãs, padronizando `Django`, `djangorestframework`, `djangorestframework-simplejwt`, `django-cors-headers`, `bcrypt`, `psycopg[binary]`, `httpx`/`requests`, `reportlab` (ou `weasyprint`/gerador PDF multiplataforma) e `python-dotenv`.
  2. **Configuração Multiplataforma e `.env`:**
     - Estruturar `.env.example` documentado (`DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `OLLAMA_BASE_URL`, `OLLAMA_INTENT_MODEL`, `OLLAMA_RESPONSE_MODEL`, `AI_TIMEOUT_SECONDS`).
     - Configurar `settings.py` com `django.db.backends.postgresql` como banco oficial padrão (removendo dependência operacional de `db.sqlite3`) e `pathlib.Path` compatível com Windows e Linux.
  3. **Scripts de Banco PostgreSQL:**
     - Criar script SQL/Python multiplataforma (`scripts/init_postgres.py` e `scripts/sql/00_create_db.sql`) para criação idempotente do banco `sigdei_db`, encoding `UTF8` e extensões básicas se aplicável.
  4. **Modelagem Relacional Oficial e Migrations Limpas:**
     - **`Setor`:** `sigla` (`BP`, `PAT`, `SEBRAE`, `PROCON`), `nome`, `participa_fomento` (`True` para `BP`/`PAT`/`SEBRAE`, `False` para `PROCON` — `RN28`), `possui_indicadores_proprios` (`False` para `PROCON`), `ativo`.
     - **`Usuario`:** `matricula` (`UNIQUE`), `nome`, `funcao`, `perfil` (`Secretário`, `Gestor`, `Colaborador`), `setor` (`FK` condicional), `primeiro_acesso`, `pergunta_seguranca`, `resposta_seguranca_hash`, `ativo`, `is_staff`/`is_superuser` separados do perfil de negócio.
     - **`Empresa`:** `cnpj` (`VARCHAR(14) UNIQUE`, validado `RNF19`), `razao_social`, `ramo_atividade` (enum oficial de 14 domínios `C10`), `criado_em`, `atualizado_em` — **sem CEP, bairro ou número**.
     - **`CampoConfiguravelSetor`:** Metadados de `RF39` (`setor`, `codigo` ex. `BP01`, `rotulo`, `tipo_dado`, `opcoes_dominio` JSON, `obrigatorio_base`, `regra_condicional` JSON declarativo, `ordem`, `ativo`).
     - **`OcupacaoCBO`:** Catálogo simplificado de ocupações CBO para `PT03`.
     - **`Atendimento` + Extensões Tipadas Setoriais / JSON Validado:** Núcleo comum (`data_atendimento` com `CHECK <= CURRENT_DATE`, `colaborador` `PROTECT`, `setor` `PROTECT`, `empresa` `PROTECT`, `ramo_atividade_snapshot`, `desfecho` enum `C11`, `criado_em`) + tabelas/colunas tipadas de alta integridade para `AtendimentoBancoPovo` (`BP01`–`BP12`), `AtendimentoPAT` (`PT01`–`PT11`), `AtendimentoSebrae` (`SB01`–`SB09`) e `AtendimentoProcon` (`PC01`), sincronizadas com o catálogo configurável (`RF39`) e protegidas por `CHECK` constraints (`BP03 <= BP02`, `BP07 >= BP06`, `BP08 >= BP07`, `PT11 >= PT10`, `PT02 >= 1`, `SB05 >= 1`) e índices compostos (`(empresa_id, setor_id, data_atendimento)`, `(setor_id, data_atendimento)`).
     - **`IndicadorCatalogo` e `ConfiguracaoPainelSetor`:** Estrutura para `RF11`, `RF12` e `RF13`.
     - **`AuditoriaConsultaIA`:** Tabela de rastreabilidade para `RF36` e `US29`.
  5. **Seeds Iniciais Idempotentes (`manage.py seed_sigdei_base`):**
     - Popular os 4 setores oficiais, lista CBO inicial, catálogo completo de campos configuráveis (`RF39`), catálogo dos 30 indicadores (`RF13`) e usuário `Secretário` inicial para bootstrap.
- **Critérios de Aceite da Parte 2:**
  - `python manage.py migrate` e `python manage.py check` executando sem erros no PostgreSQL.
  - Nenhum campo removido (`cep`, `bairro`, `numero`, `duracao`) ou app obsoleto (`projects`, `oficios`, RAG) presente no schema ativo.
  - Testes automatizados de integridade de modelo, constraints PostgreSQL e seeds passando.

---

## PARTE 3 — Autenticação, Usuários e Controle de Acesso (RBAC)
- **Objetivo:** Concluir e blindar todo o módulo de identidade, perfis oficiais de negócio e segregação setorial (`RF01`–`RF09`, `RF28`, `RNF01`, `RNF02`, `RNF10`, `RN01`–`RN06`, `RN08`).
- **Ações Técnicas Planejadas:**
  1. Implementar `AuthService` e `UserService` desacoplados das views DRF (`SRP`).
  2. Implementar política de permissão declarativa (`IsSecretario`, `IsSecretarioOrGestor`, `SectorVisibilityStrategy`).
  3. Validar senha forte (`RNF10`: >=6 chars, maiúscula, minúscula, dígito e especial) em todos os fluxos.
  4. Ajustar fluxo de **Primeiro Acesso** (obrigatoriedade de redefinir senha provisória + cadastrar frase e resposta de segurança com hash `bcrypt` antes de liberar demais endpoints).
  5. Implementar **Alteração de Senha** autenticada (`RF04`/`US03`) e **Recuperação de Senha** exclusiva por frase de segurança (`RF09`/`RN03`/`US04`) com throttling anti-força bruta.
  6. Adequar listagem, busca por nome/matrícula (`RF07`) e filtro por setor (`RF08`): `Secretário` vê/filtra todos (`RF06`); `Gestor` consulta apenas seu setor (`RF05`); `Colaborador` bloqueado (`403`).
  7. Implementar exclusão inteligente (`RF28`/`US06`): deleção física se não houver atendimentos vinculados; **inativação lógica (`ativo=False`)** caso existam atendimentos, preservando autoria histórica e revogando login.
  8. Atualizar telas `login.html`, `primeiro-acesso.html`, `recuperar-senha.html`, `usuarios.html` e `perfil.html` refletindo os perfis `Secretário`, `Gestor` e `Colaborador`.
- **Critérios de Aceite da Parte 3:**
  - 100% dos critérios de aceitação de `US01` a `US06` cobertos e aprovados em testes automatizados no PostgreSQL.

---

## PARTE 4 — Empresas e Registro Dinâmico de Atendimentos
- **Objetivo:** Implementar o cadastro único de empresas por CNPJ (`RNF19`) e o motor transacional de registro de atendimentos dirigido por configuração (`RF10`, `RF29`–`RF31`, `RF37`–`RF39`, `RF41`, `RNF13`, `RNF17`–`RNF19`).
- **Ações Técnicas Planejadas:**
  1. **Módulo de Empresas (`companies`):**
     - Validador `CNPJValidator` (numérico e alfanumérico padrão RFB `RNF19`), normalização em caixa alta sem pontuação e prevenção de duplicidade (`RN21`).
     - Endpoint `GET /api/companies/lookup/<cnpj>/` retornando dados cadastrais (`razao_social`, `ramo_atividade`), aviso de outros setores (`RF31`/`US10`) e **histórico compartilhado autorizado (`RF41`)** filtrado por `ProconSecrecyPolicy` (`RNF17`).
  2. **Motor de Regras e Formulário Configurável (`RF39` + `Composite`):**
     - Endpoint `GET /api/attendances/form-schema/` entregando ao usuário autenticado o Núcleo Comum + campos ativos configurados para o seu setor no banco de dados (ou seletor de setor caso aplicável em homologação administrativa, mantendo gravação vinculada ao setor autenticado conforme `RN23`).
     - Árvore de validação **Composite** (`RequiredFieldRule`, `ConditionalRequiredRule`, `ComparisonRule`, `DomainEnumRule`, `MaxDateTodayRule`, `MaxTenRequiredFieldsRule` para `RNF18`) executada sem `eval`.
  3. **Processamento Transacional (`Factory` + `Template Method` + `Observer`):**
     - `AttendanceProcessorFactory` selecionando `BancoDoPovoProcessor`, `PatProcessor`, `SebraeProcessor` ou `ProconProcessor` (escopo reduzido: Núcleo Comum + `PC01` + Desfecho, `RF37`).
     - `AbstractAttendanceProcessor.register()` executando as etapas invariantes dentro de `transaction.atomic()`, calculando campos automáticos (`SB09` nº de atendimentos anteriores no SEBRAE) e disparando `AttendanceRegistered` via `transaction.on_commit()` (**Observer**).
  4. **Frontend de Atendimento Único (`atendimentos.html` / `atendimentos.js`):**
     - Renderização dinâmica dos campos a partir de `/api/attendances/form-schema/` (sem campos chumbados por setor no HTML), máscara alfanumérica de CNPJ, card de aviso multissetorial (`RF31`) + linha do tempo `RF41` e tabela de histórico recente do setor.
- **Critérios de Aceite da Parte 4:**
  - Critérios de aceitação de `US08`, `US09`, `US10`, `US12`, `US13`, `US14` e `RF41` validados por testes unitários e de integração transacional nos 4 setores.

---

## PARTE 5 — Catálogo Oficial de Indicadores e Views SQL no PostgreSQL
- **Objetivo:** Construir o núcleo analítico oficial no PostgreSQL para cálculo automático de todos os indicadores setoriais e cruzados (`RF11`–`RF13`, `RF21`–`RF24`, `RF33`, `RF34`, `RF40`, `RN07`, `RN15`–`RN19`, `RN22`, `RN24`, `RN28`).
- **Ações Técnicas Planejadas:**
  1. **Migrations SQL de Views Oficiais no PostgreSQL:**
     - **Banco do Povo (`BP-I1` a `BP-I9`):** Views tipadas cobrindo volume liberado (`BP-I1`), ticket médio (`BP-I2`), conversão proposta→liberação (`BP-I3`), tempo médio de análise em dias `BP07 - BP06` (`BP-I4`), tempo médio protocolo→liberação em dias `BP08 - BP06` (`BP-I5`), taxa de indeferimento por motivo (`BP-I6`), distribuição por finalidade (`BP-I7`), ocupações declaradas por R$ 100 mil (`BP-I8`) e crédito liberado por ramo de atividade (`BP-I9`).
     - **PAT (`PT-I1` a `PT-I9`):** Vagas captadas (`PT-I1`), vagas preenchidas (`PT-I2`), taxa de aproveitamento (`PT-I3`), taxa de preenchimento (`PT-I4`), tempo médio de preenchimento em dias `PT11 - PT10` (`PT-I5`), ranking CBO (`PT-I6`), motivos de não contratação (`PT-I7`), empresas parceiras ativas (`PT-I8`) e perfil salarial (`PT-I9`).
     - **SEBRAE Aqui (`SB-I1` a `SB-I8`):** Atendimentos realizados (`SB-I1`), MEIs formalizados (`SB-I2`), conversão orientação→formalização (`SB-I3`), carga horária ofertada em minutos `Σ SB06` (`SB-I4`), participantes capacitados (`SB-I5`), demanda por tema (`SB-I6`), nota média de satisfação (`SB-I7`) e taxa de retorno `SB09 >= 1` (`SB-I8`).
     - **Indicadores Cruzados de Fomento (`IC-01` a `IC-04` + Trilha `RF34`):**
       - `vw_ic_01_trilha_sebrae_bp` (`data_liberacao_bp > data_atendimento_sebrae`);
       - `vw_ic_02_retorno_emprego_credito` (`vagas PT02 com PT10 > BP08` por R$ 100 mil liberados);
       - `vw_ic_03_jornada_completa` (CNPJs com trilha cronológica `SEBRAE → BP → PAT`);
       - `vw_ic_04_empresas_multissetoriais` e `vw_trilha_empresas_fomento` (presentes em >= 2 setores dentre `BP`, `PAT`, `SEBRAE`, excluindo `PROCON` conforme `RN28` e protegendo `RN22`).
     - **Série Histórica Mensal (`RF27`):** Consultas parametrizadas de agregação mensal (`1..12`) por ano.
  2. **Padrões `Strategy` e `Facade`:**
     - Implementar `IndicatorStrategy` e `ChartMappingStrategy` (`numero` → `bar`, `tempo_minutos`/`tempo_dias` → `line`, `porcentagem` → `doughnut`).
     - Implementar `IndicatorFacade` provendo a mesma fonte única de verdade para Dashboards, Relatórios PDF e Assistente GAFIA, além da configuração de seleção de painel por `Gestor` (`RF11`) e `Secretário` (`RF12`).
- **Critérios de Aceite da Parte 5:**
  - Testes matemáticos exaustivos no PostgreSQL validando fórmulas, divisões por zero (`NULLIF`/`COALESCE`), filtros de período, evolução anual, bloqueio do PROCON em cruzamentos (`RN28`) e permissões `RN15`/`RN19`.

---

## PARTE 6 — Frontend Aprimorado, Dashboards e Exportação PDF
- **Objetivo:** Evoluir o frontend mantendo a identidade visual institucional e entregando dashboards completos, responsivos, auto-atualizáveis e relatórios PDF oficiais (`RF14`–`RF27`, `RF33`, `RF34`, `RNF05`, `RNF06`, `RNF09`).
- **Ações Técnicas Planejadas:**
  1. **Limpeza e Organização Visual da Navegação:**
     - Remover itens obsoletos do menu lateral (`Projetos`, `Ofícios`, `Lançar Indicadores Manual`) e exibir itens estritamente conforme perfil (`Usuários` para `Secretário`/`Gestor`; `Impacto Cruzado` e `Assistente GAFIA` para `Secretário`/`Gestor`; `Atendimentos` e `Painel Setorial` conforme lotação).
     - Aprimorar responsividade mobile/tablet/desktop, acessibilidade (teclado, ARIA, contraste) e feedback visual de carregamento/erros.
  2. **Dashboards Setoriais e Estratégico (`dashboard.html` / `dashboard.js`):**
     - Cards resumidos no topo (`RF25`).
     - Renderização automática `Chart.js` fiel a `RN10`–`RN13` (barras, linha, donut) respeitando a seleção configurada do setor (`RF11`/`RF12`).
     - Abas/seções para **Tabela Detalhada (`RF26`)**, **Evolução Anual (`RF27`)** e, para `Secretário`/`Gestor`, **Painel Consolidado de Empresas Multissetoriais e Trilha de Atendimento (`RF34`)**.
     - **Atualização Automática (`RF20`/`RN18`):** Endpoint leve de versão/SSE alimentado pelo **Observer** + `BroadcastChannel` atualizando gráficos automaticamente quando novos atendimentos são registrados.
  3. **Módulo de Relatórios e Exportação PDF (`relatorios.html` + `ReportFacade` / `ReportBuilder`):**
     - Exportação em PDF do painel filtrado (`RF15`/`US25`) e do Relatório de Impacto Cruzado (`RF33`/`US26`), contendo cabeçalho institucional da Prefeitura de Iracemápolis, período de referência, setor, cards, representações gráficas/tabelas auditáveis e observância estrita de `RN15` e `RN22`.
- **Critérios de Aceite da Parte 6:**
  - Fluxos de `US17` a `US27` funcionais ponta a ponta e verificados automatizadamente.

---

## PARTE 7 — Assistente de Inteligência Artificial GAFIA
- **Objetivo:** Implementar o assistente exclusivo de indicadores oficiais com Ollama local (`qwen2.5:1.5b` + `llama3.2:3b`), chamada estruturada a views fechadas, transparência de fontes e auditoria completa (`RF35`, `RF36`, `RNF11`–`RNF14`, `RN19`, `RN22`, `US28`, `US29`).
- **Ações Técnicas Planejadas:**
  1. **Infraestrutura e Adapters (`OllamaClient`, `QwenAdapter`, `LlamaAdapter`):**
     - Cliente HTTP resiliente apontando para `OLLAMA_BASE_URL` local, sem dependências externas de nuvem e sem LlamaIndex/RAG.
     - `QwenAdapter` (`qwen2.5:1.5b`) com *structured output* / schema JSON estrito selecionando apenas funções do `AuthorizedFunctionRegistry` e extraindo `setor`, `data_inicio`, `data_fim`, `ano` ou `comparacao_periodos`.
     - `LlamaAdapter` (`llama3.2:3b`) recebendo exclusivamente os resultados numéricos oficiais retornados pelo `IndicatorFacade` e redigindo interpretação clara em português, com instrução estrita de zero invenção numérica (quando a view retornar vazio/zero registros, informar explicitamente que não há dados cadastrados no período — `US29`).
  2. **Segurança, Governança e Permissão na Fonte:**
     - Restringir `/api/assistant/*` a `Secretário` e `Gestor` (`RN19`); para `Gestor`, permitir indicadores do próprio setor e indicadores cruzados autorizados (`RN15`/`RN19`), bloqueando indicadores detalhados de outros setores; para `Colaborador`, negar com `HTTP 403`.
     - Garantir que nenhuma função do registro exponha CNPJ/razão social do PROCON (`RN22`, `UC02`).
  3. **Decorator de Auditoria e SLA (`RF36`, `RNF14`, `US29`):**
     - Implementar `AuditedExecutionDecorator` e `TimeoutAndMetricsDecorator` gravando cada interação em `AuditoriaConsultaIA` e anexando metadados obrigatórios de fonte (`setor`, `periodo`, `views_consultadas`, `tempo_ms`) na resposta.
  4. **Interface do Chat (`chat.html` / `chat.js`):**
     - Atualizar interface preservando visual institucional, removendo upload/indexação de documentos (escopo removido), adicionando sugestões rápidas de perguntas sobre indicadores setoriais e cruzados, badges visíveis de **Fonte Oficial (View + Setor + Período)** em cada mensagem e consulta ao histórico auditável do usuário (`US29`).
- **Critérios de Aceite da Parte 7:**
  - Critérios de `US28`, `US29` e `UC02` aprovados em testes unitários e testes reais com Ollama local.

---

## PARTE 8 — Bateria Completa de Testes, Segurança e Revisão SOLID
- **Objetivo:** Validar rigorosamente todo o sistema integrado em PostgreSQL e Ollama local, garantindo estabilidade, segurança LGPD e conformidade arquitetural.
- **Ações Técnicas Planejadas:**
  1. Consolidar comando de dados de demonstração realistas (`manage.py seed_sigdei_demo`) cobrindo os 4 setores, jornadas `SEBRAE → BP → PAT`, CNPJs numéricos e alfanuméricos, meses distribuídos no ano e casos de sigilo PROCON.
  2. Executar e ampliar suíte automatizada cobrindo:
     - Testes unitários de validadores, regras **Composite**, **Strategies**, **Factory**, **Template Method**, **Builder**, **Adapters** e **Observer**;
     - Testes de integração de API + PostgreSQL para todos os 40 RFs e 26 RNs ativos;
     - Testes de penetração RBAC e sigilo PROCON (`RNF17`, `RN22`);
     - Testes reais de integração com `qwen2.5:1.5b` e `llama3.2:3b` via Ollama;
     - Verificação de fluxos E2E em navegador real (login, 1º acesso, atendimento nos 4 setores, dashboards, PDF e chat IA).
  3. Realizar inspeção estática de aderência aos princípios SOLID e ausência de resíduos de funcionalidades removidas.
- **Critérios de Aceite da Parte 8:**
  - 100% da suíte automatizada verde no PostgreSQL, zero vazamentos de permissão/sigilo e fluxos visuais homologados.

---

## PARTE 9 — Preparação para Produção, Documentação Final e Entrega
- **Objetivo:** Preparar o SIGDEI para implantação real na rede local da Prefeitura Municipal de Iracemápolis (Windows ou Linux) e sincronizar todos os artefatos acadêmicos e técnicos para a banca final (30/11/2026).
- **Ações Técnicas Planejadas:**
  1. Criar scripts de inicialização, verificação de saúde e parada para **Windows** (`scripts/windows/*.ps1`, `iniciar.bat` atualizado) e **Linux** (`scripts/linux/*.sh`, unit file `systemd` opcional).
  2. Criar scripts de backup e restauração do PostgreSQL (`pg_dump` / `pg_restore` documentados).
  3. Configurar suporte HTTPS para rede local (`RNF08`, `RNF15`) e checklist de segurança Django (`check --deploy`).
  4. Atualizar diagramas UML definitivos em PlantUML (Casos de Uso, Atividades, Classes de Domínio, Padrões GoF, Sequência e Componentes) refletindo **exatamente** as classes, métodos e views implementados no código final.
  5. Atualizar `SIGDEI_Postman_Collection.json`, `README.md`, manual de instalação/operação e roteiro de demonstração executiva para o cliente Alexandre Dantas e banca avaliadora.
- **Critérios de Aceite da Parte 9:**
  - Repositório íntegro, documentação 100% sincronizada com o código, matriz de rastreabilidade fechada em `Testado` e sistema pronto para apresentação e produção local.
