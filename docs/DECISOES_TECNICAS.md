# DECISÕES TÉCNICAS E ARQUITETURAIS — SIGDEI

> **Versão:** 1.0 (Parte 1)  
> **Data:** 23/11/2026  
> **Finalidade:** Registrar formalmente todas as decisões arquiteturais, escolhas de modelagem, justificativas de padrões de projeto e resoluções de conflitos documentais aplicadas ao SIGDEI, servindo como registro de decisão arquitetural (*ADR — Architecture Decision Log*).

---

## 1. Registro de Decisões Arquiteturais (ADRs)

### DT-01 — Adoção de Monólito Modular em 4 Camadas com Django + DRF
- **Contexto:** O sistema será publicado em servidor próprio na rede local da Prefeitura Municipal de Iracemápolis (`RNF15`), operado por equipe enxuta e sem infraestrutura de nuvem distribuída.
- **Decisão:** Estruturar o backend como um **Monólito Modular em 4 Camadas** (*Apresentação/API → Aplicação/Fachadas/Serviços → Domínio/Regras/Padrões → Infraestrutura/PostgreSQL/Ollama*), organizado em apps coesos (`users`, `companies`, `attendances`, `indicators`, `reports`, `assistant`).
- **Justificativa:** Maximiza simplicidade operacional em Windows e Linux, garante transações ACID nativas no PostgreSQL (`RNF13`), elimina latência/pontos de falha de ferramentas intermediárias (como o antigo `n8n`) e aplica claramente os princípios SOLID (`SRP`, `OCP`, `DIP`).

---

### DT-02 — PostgreSQL Oficial desde o Desenvolvimento com Views SQL como Fonte Única de Verdade
- **Contexto:** O repositório legado operava sobre SQLite (`db.sqlite3`) e possuía parte dos indicadores na tabela manual `Atividade` e parte em agregações ORM Python. A Seção 6.1 determina criar o PostgreSQL do zero e `RF13`/`RNF03`/`RNF11` exigem PostgreSQL com conjunto fechado de Views tipadas.
- **Decisão:**
  1. Configurar **PostgreSQL** como banco oficial em todos os ambientes (desenvolvimento, testes de integração, demonstração e produção).
  2. Implementar todos os indicadores oficiais (`BP-I1`–`BP-I9`, `PT-I1`–`PT-I9`, `SB-I1`–`SB-I8` e `IC-01`–`IC-04`) como **Views SQL versionadas via migrations Django (`RunSQL`)**.
  3. Fazer o `IndicatorFacade` consultar essas Views SQL para alimentar simultaneamente os **Dashboards**, os **Relatórios PDF** e o **Assistente GAFIA**.
- **Justificativa:** Impede divergência matemática entre tela, PDF e chat de IA; garante auditabilidade (`RF36`, `US29`); permite impor sigilo na própria definição da View (`RN22`, `RN28`); e cumpre `RNF11` sem jamais permitir geração de SQL arbitrário por LLM.

---

### DT-03 — Armazenamento Relacional com Colunas Fortemente Tipadas em `ValorCampoAtendimento` (`RF39` + `RF40`)
- **Contexto:** `RF39` exige que os campos específicos de cada setor sejam definidos por configuração sem alteração de código sobre uma tela única, enquanto `RF13`/`RF40`/`RNF11` exigem Views SQL eficientes e fortemente tipadas no PostgreSQL. Avaliaram-se na Parte 2 três alternativas (Seção 17): colunas tipadas por categoria em tabela relacional, múltiplas tabelas por setor ou `JSONB` livre.
- **Decisão Implementada na Parte 2:** Adotar **Estrutura Relacional Normalizada com Colunas Tipadas por Categoria** (`CampoSetor` + `ValorCampoAtendimento`):
  - `CampoSetor` persiste os metadados configuráveis (`codigo`, `nome`, `tipo_dado`, `obrigatorio`, `automatico`, `condicao_obrigatoria`, `validacao`, `dominio_valores`, `ordem`, `ativo`), validados pela estrutura declarativa **Composite** (`sector/domain/validation_specs.py`) sem `eval` ou SQL arbitrário.
  - `ValorCampoAtendimento` vincula `(atendimento, campo)` com unicidade estrita (`UNIQUE`) e armazena o valor em **exatamente uma** coluna nativa correspondente ao `tipo_dado`: `valor_texto` (`TEXT`), `valor_inteiro` (`INTEGER`), `valor_decimal` (`NUMERIC(14,2)` para valores monetários e decimais), `valor_data` (`DATE`), `valor_booleano` (`BOOLEAN`) ou `id_ocupacao_cbo` (`FK -> ocupacoes_cbo`), protegida por `CheckConstraint` (`ck_valor_campo_exatamente_uma_coluna`) e pela trigger PostgreSQL `trg_enforce_valor_campo_mesmo_setor`.
  - O campo `BP12` (*"Recebeu orientação prévia do SEBRAE Aqui?"*), cujo domínio oficial no Template possui três opções explícitas (`Sim`, `Não`, `Não sabe`) sendo campo obrigatório, foi classificado como `enumeracao` fechada para distinguir inequivocamente a resposta `"Não sabe"` de ausência de preenchimento (`NULL`), mantendo `PT06` e `SB04` como booleanos puros (`TRUE`/`FALSE`).
- **Justificativa:** Evita `JSONB` indiscriminado, elimina casts frágeis de texto para `NUMERIC`/`DATE` nas futuras Views SQL da Parte 5, permite índices compostos nativos `(id_campo, valor_data)` / `(id_campo, valor_decimal)` / `(id_campo, valor_texto)` e respeita integralmente o `OCP` (`RF39` — novos campos compatíveis são adicionados por configuração sem alterar DDL de tabelas).

---

### DT-04 — Separação Estrita entre Perfis de Negócio e Superusuário Técnico
- **Contexto:** O código atual usa o perfil `'Administrador'` e a flag individual `visao_estrategica` (`RN26`). Porém, `RN26` foi riscada na revisão de 18/11/2026 e a Seção 9 define como únicos perfis de negócio: `Secretário`, `Gestor` e `Colaborador`.
- **Decisão:**
  - Os perfis de negócio do modelo `Usuario` serão exclusivamente `'Secretário'`, `'Gestor'` e `'Colaborador'` (`RN05`).
  - As flags nativas do Django (`is_superuser`, `is_staff`) ficam restritas ao **superusuário técnico de manutenção**, não concedendo silenciosamente papel de negócio fora das regras explícitas.
  - O acesso aos indicadores cruzados (`RF33`), dashboard consolidado (`RF34`) e Assistente GAFIA (`RF35`) decorre diretamente do perfil `'Secretário'` ou `'Gestor'` conforme `RN15` e `RN19` vigentes, eliminando o campo `visao_estrategica`.

---

### DT-05 — Seleção Criteriosa de Padrões GoF (Sem *Overengineering*)
- **Decisão:**
  - **Adotados (9 padrões com problema real no SIGDEI):** `Strategy`, `Simple Factory` (documentada em contraste com `Factory Method`), `Template Method`, `Adapter`, `Facade`, `Observer` (pós-commit via `transaction.on_commit`), `Composite` (validador declarativo sem `eval`), `Builder` (relatórios PDF estruturados) e `Decorator` (auditoria e SLA de tempo `RNF14` na IA).
  - **Rejeitados justificadamente:** `Abstract Factory` (não há múltiplas famílias intercambiáveis de objetos por setor além do processador já resolvido por Factory + metadados), `Singleton` manual (anti-pattern para testes paralelos e injeção de dependência `DIP` em Python) e `Command`/`State`/`Mediator` onde não agregam valor ao escopo atual.

---

### DT-06 — Arquitetura Dual-Model do Assistente GAFIA (`qwen2.5:1.5b` + `llama3.2:3b`)
- **Contexto:** `RNF12` e Seção 6.6 exigem o uso conjunto de `qwen2.5:1.5b` e `llama3.2:3b` via Ollama local, sem SQL arbitrário, sem RAG e respeitando limite de latência (`RNF14`).
- **Decisão:** Dividir responsabilidades segundo o perfil técnico de cada modelo:
  1. **`qwen2.5:1.5b` (`QwenAdapter` → `IntentClassifier`):** Modelo leve e rápido dedicado à **classificação da pergunta e extração estruturada JSON** (`function_name`, `setor`, `data_inicio`, `data_fim`, `ano`) sobre o catálogo fechado de funções autorizadas (`RNF11`), com temperatura `0.0`.
  2. **Execução Determinística Python + PostgreSQL:** O backend valida permissões (`RN15`, `RN19`, `RN22`), executa a View SQL correspondente e obtém os números exatos.
  3. **`llama3.2:3b` (`LlamaAdapter` → `ResponseGenerator`):** Modelo com maior fluidez textual dedicado à **interpretação e explicação gerencial em português** estritamente ancorada nos números retornados, seguido da anexação determinística das fontes (`view`, `setor`, `periodo`) pelo código Python (`RF36`) e gravação em `AuditoriaConsultaIA` (`US29`).

---

### DT-07 — Atualização Automática de Dashboards (`RF20` / `RN18`) Compatível com Windows e Linux
- **Contexto:** `RF20` exige atualização automática dos gráficos após o registro de novos atendimentos, e a aplicação deve rodar tanto em Windows quanto em Linux sem exigir infraestrutura pesada externa (como Redis/Celery obrigatórios).
- **Decisão:** Utilizar o **Observer** pós-commit (`AttendanceRegistered` → `DashboardVersionTracker`) combinado com endpoint leve de stream/versão (`/api/indicators/stream-version/` via SSE ou polling curto condicional com `ETag`/`If-None-Match` + `BroadcastChannel` no navegador para sincronia instantânea na mesma estação). Isso garante atualização em tempo quase real sem recarregar a página (`US22`) e funciona nativamente em Windows e Linux sem processos extras frágeis.

---

## 2. Resolução Oficial dos Conflitos Documentais Identificados

Aplicando estritamente a **Hierarquia das Fontes (Seção 5 do prompt)**, os seguintes conflitos encontrados durante a auditoria foram resolvidos e documentados:

| ID | Conflito Encontrado nos Documentos | Resolução Aplicada (Hierarquia Seção 5) |
| --- | --- | --- |
| **CONF-01** | `C09 (CEP)` e `C10 (Número)` foram riscados na tabela do Núcleo Comum, mas menções residuais a `bairro`, `CEP` e `número` permaneceram no texto de `RF29`, `RF38`, `RN25`, `US08`, `IC-07` e `image8.png`. | **Prevalece a Decisão 6.5 (Nível 1):** `CEP`, `bairro` e `número do endereço` estão definitivamente removidos. `Empresa` contém apenas `CNPJ`, `razão social` e `ramo de atividade`. `IC-07` (mapa territorial por bairro) fica tecnicamente inviabilizado e fora do escopo ativo. |
| **CONF-02** | `RF38` menciona `duração` no texto antigo (23/09/2026), mas a Seção 2.5 do Template explica que duração saiu em 15/09 e a Decisão 6.5 confirma sua remoção. | **Prevalece a Decisão 6.5 (Nível 1):** Não há campo de duração genérica do atendimento. Permanecem normalmente os indicadores de tempo entre datas específicas (`BP-I4`, `BP-I5`, `PT-I5`) e a carga horária de cursos `SB06` (`SB-I4`). |
| **CONF-03** | A Seção 4 do Template ainda exibe tabelas de campos `PC03`–`PC10` e indicadores `PC-I1`–`PC-I8` do PROCON, mas `RF37` (rev. 18/11/2026) e Seção 8 determinam escopo reduzido. | **Prevalece a Seção 8 e `RF37` rev. 18/11 (Níveis 1 e 2):** PROCON registra apenas Núcleo Comum + `PC01` (Tipo de registro) + `Desfecho`, sem indicadores setoriais próprios e sem participar dos cruzamentos de fomento (`RN28`). |
| **CONF-04** | `TAP` (linha 423) e `UC02` mencionam painel cruzado "restrito ao Secretário" ou a "`visao_estrategica` (`RN26`)", enquanto `RF35`, `RN15` e `RN19` vigentes concedem acesso ao Secretário **e aos Gestores** (e `RN26` foi riscada). | **Prevalecem Seção 9, `RF35`, `RN15` e `RN19` sobre `TAP`/`UC02` (Níveis 1, 3 e 5 sobre 9 e 10):** `Secretário` e `Gestor` acessam `RF33`, `RF34` e `RF35` (com `Gestor` restrito ao próprio setor quando consultar indicadores setoriais detalhados); `Colaborador` é bloqueado (`403`). |
| **CONF-05** | `UC01` (linhas 1162 e 1169–1172) ainda menciona CPF para pessoa física e busca por raiz de 8 dígitos do CNPJ, embora `RNF16` e `US11` estejam riscados. | **Prevalecem Seção 17, `RN27` e exclusão de `RNF16`/`US11` (Níveis 1, 2 e 5 sobre 9):** O sistema atende exclusivamente via CNPJ completo de 14 posições (`RNF19`), sem CPF e sem sugestão por raiz de CNPJ. |
| **CONF-06** | PDFs antigos (`TAP v02`, `Dicionário EAP v01/v02`) mencionam recuperação de senha via Google OAuth 2FA e `n8n`. | **Prevalecem Seção 6.4/6.6 e `RF09`/`RN03`/`RNF13` (Níveis 1 a 5 sobre 10):** Recuperação exclusiva por frase de segurança; orquestração 100% Python local sem `n8n` e sem OAuth externo. |
| **CONF-07** | URL de repositório diverge entre `gafia/.git` (`sofia-camargo/setor-publico.git`), Seção 3 do prompt / `origem/` (`sofia-camargo/setor-publico-2.0.git`) e linha 365 do Template (`Klaus-Dipres/setor-publico-2.0`). | **Prevalece a Seção 3 do prompt (Nível 1):** O repositório oficial alvo é `https://github.com/sofia-camargo/setor-publico-2.0`, preservando o histórico e sem executar push/alteração destrutiva de remote sem confirmação da equipe (`PEND-02`). |
