# Padrões de Projeto GoF e Princípios SOLID — SIGDEI

## 1. Status Real na Parte 2: Implementados vs. Planejados (Transparência Arquitetural)

Para rigor acadêmico e técnico, distingue-se explicitamente o que **foi efetivamente implementado na Fundação Técnica (Parte 2)** do que **está preparado/planejado para as Partes 3 a 7**:

| Padrão / Princípio | Status Após a Parte 2 | Artefatos Reais no Código / Próxima Etapa |
| --- | --- | --- |
| **Composite (GoF)** | **Implementado (Representação e Validador Estrutural)** | Implementado em `sistema/backend/sector/domain/validation_specs.py` (`DeclarativeSpecNode`, `LeafConditionSpec`, `CompositeConditionSpec`, `LeafValidationSpec`, `CompositeValidationSpec`), validando `condicao_obrigatoria` e `validacao` de `CampoSetor` sem `eval`. A avaliação dinâmica sobre payloads de atendimento ocorrerá na **Parte 4**. |
| **Strategy (GoF)** | **Preparado (Contratos e Resolução de Gráficos)** | Contratos e mapeamento determinístico `tipo_dado -> tipo_grafico` (`RN10`–`RN13`) implementados em `sistema/backend/sector/domain/indicator_contracts.py`. Estratégias de execução sobre as Views SQL oficiais serão implementadas na **Parte 5**. |
| **Iterator (Nativo)** | **Aplicado nativamente** | `QuerySet`, transações e iteração idempotente nos comandos `seed_setores`, `seed_dominios`, `seed_campos_setoriais`, `seed_catalogo_indicadores` e `seed_configuracao_inicial`. |
| **Factory Method / Simple Factory** | **Planejado (Parte 4)** | Seleção do processador de atendimento a partir do setor autenticado (`RN23`) durante a implementação dos fluxos da **Parte 4**. |
| **Template Method (GoF)** | **Planejado (Parte 4)** | Esqueleto transacional `AbstractAttendanceProcessor` será implementado na **Parte 4**. |
| **Observer (GoF)** | **Planejado (Partes 4 e 6)** | Eventos pós-commit (`transaction.on_commit`) serão conectados quando o fluxo completo de atendimentos e a atualização automática de painéis (`RF20`) entrarem nas **Partes 4 e 6** (sem observadores vazios na Parte 2). |
| **Façade (GoF)** | **Planejado (Partes 5, 6 e 7)** | `IndicatorFacade` (Parte 5), `ReportFacade` (Parte 6) e `AssistantFacade` (Parte 7). |
| **Builder (GoF)** | **Planejado (Parte 6)** | `ReportBuilder` para exportação PDF estruturada (`RF15`, `RF33`) na **Parte 6**. |
| **Adapter & Decorator (GoF)** | **Planejados (Parte 7)** | `OllamaClient`, `QwenAdapter`, `LlamaAdapter` e decoradores de timeout/auditoria (`RNF14`, `RF36`) na **Parte 7**. |
| **Singleton & Abstract Factory** | **Descartados / Removidos** | Cache global manual `loaded_index` em `ai_docs/views.py` foi **removido** na Parte 2; conexões PostgreSQL ficam sob gestão exclusiva do Django. |

---

## 2. Aplicação dos Cinco Princípios SOLID no SIGDEI

### 2.1 S — *Single Responsibility Principle* (Responsabilidade Única)
- **Problema encontrado na auditoria:** `users/views.py` (659 linhas), `indicadores.html` (756 linhas) e `ai_docs/rag.py` misturam autenticação, hash `bcrypt`, regras de autorização, queries ORM, formatação textual e chamadas HTTP externas.
- **Aplicação prática:** Cada módulo/classe terá uma única razão para mudar:
  - `CNPJValidator`: apenas normalização e cálculo de dígitos verificadores (`RNF19`);
  - `CompanyService`: apenas ciclo de vida de `Empresa` e histórico autorizado (`RF29`–`RF31`, `RF41`);
  - `AbstractAttendanceProcessor`: apenas fluxo transacional de registro de atendimento;
  - `ValidationRule` (Composite): apenas validação de metadados e domínios de campos (`RF39`);
  - `IndicatorStrategy`: apenas obtenção e tipagem de métricas sobre as Views SQL;
  - `ReportBuilder`: apenas estruturação de documentos PDF;
  - `OllamaClient` / `QwenAdapter` / `LlamaAdapter`: apenas comunicação e adaptação dos modelos de IA;
  - `AuditService`: apenas persistência de trilhas de auditoria.

### 2.2 O — *Open/Closed Principle* (Aberto para Extensão, Fechado para Modificação)
- **Problema a resolver:** Adicionar um novo indicador no catálogo (`RF13`) ou um novo campo configurável em um setor (`RF39`) não pode exigir abrir e editar simultaneamente código do dashboard, do exportador PDF e do assistente de IA.
- **Aplicação prática:** O catálogo de indicadores associa cada código (`BP-I1`, `IC-01`, etc.) à sua `view_origem`, `tipo_dado` e `IndicatorStrategy`. O `Dashboard`, o `ReportBuilder` e o `AssistantFacade` iteram sobre o catálogo registrado: cadastrar um novo indicador com sua View SQL o disponibiliza automaticamente nas três saídas, com o gráfico determinado pelo `tipo_dado` (`RN10`–`RN13`).

### 2.3 L — *Liskov Substitution Principle* (Substituição de Liskov)
- **Aplicação prática:**
  - Qualquer subclasse de `AbstractAttendanceProcessor` (inclusive `ProconAttendanceProcessor`, que tem escopo reduzido) deve honrar o contrato base: nunca ignorar a validação do núcleo comum (`RN09`, `RN23`, `RN27`) e sempre retornar um objeto/DTO de `Atendimento` válido e auditado.
  - Qualquer implementação de `IndicatorStrategy` deve retornar a mesma estrutura `IndicatorResult` (tratando denominador zero como `valor=None` / `"Não calculável"`, nunca lançando `ZeroDivisionError` ou retornando `0%` falso).
  - `Procon` não implementará `IndicatorStrategy` vazia/falsa que quebre contratos (respeitando a ausência de indicadores setoriais próprios — Seção 8).

### 2.4 I — *Interface Segregation Principle* (Segregação de Interfaces)
- **Aplicação prática:** Em vez de uma interface monolítica `AIService`, definimos protocolos enxutos via `typing.Protocol`:
  - `IntentClassifier` (apenas `select_functions(...)`, implementado por `QwenAdapter`);
  - `ResponseGenerator` (apenas `generate_answer(...)`, implementado por `LlamaAdapter`);
  - `IndicatorReader` (apenas leitura de indicadores, sem métodos de configuração de painel).

### 2.5 D — *Dependency Inversion Principle* (Inversão de Dependência)
- **Aplicação prática:** `AssistantFacade` recebe `IntentClassifier`, `ResponseGenerator`, `IndicatorReader` e `AuditLogger` via construtor (com *defaults* de produção em uma função fábrica simples, sem frameworks pesados de IoC). Nos testes automatizados (Parte 8), dublês em memória substituem o Ollama em milissegundos, enquanto testes de integração injetam os adaptadores reais.

---

## 3. Detalhamento dos Padrões de Projeto Selecionados

### 3.1 Strategy (GoF — Comportamental) [Prioritário]
- **Problema real:** O SIGDEI possui indicadores numéricos, temporais (minutos e dias) e percentuais, distribuídos em 3 setores de fomento (`BP`, `PAT`, `SEBRAE`) mais indicadores cruzados (`IC-01` a `IC-04`), além de regras estritas de visualização gráfica (`RN10`–`RN13`).
- **Componentes participantes:** `IndicatorStrategy` (`Protocol`), `SectorSqlViewIndicatorStrategy` (parametrizada por metadados do catálogo para evitar proliferação artificial de 26 classes quase idênticas!), `CrossIndicatorStrategy` e `ChartTypeResolutionStrategy`.
- **Risco evitado:** Não criar uma classe separada para cada um dos 30 indicadores; usar configuração + estratégias por família de cálculo.

### 3.2 Factory (Simple Factory vs. Factory Method GoF) [Prioritário — Decisão Documentada]
- **Problema real:** Selecionar o processador de atendimento correto exclusivamente a partir do `setor` do usuário autenticado (`RN23`), impedindo adulteração de setor via payload HTTP.
- **Avaliação Arquitetural Honesta:** Como a criação do processador depende de um mapeamento determinístico `CodigoSetor -> Subclasse de AbstractAttendanceProcessor` (`BP`, `PAT`, `SEBRAE`, `PROCON`) sem necessidade de polimorfismo na própria fábrica, uma **Simple Factory parametrizada por registro (`AttendanceProcessorFactory`)** resolve o problema com menor complexidade acidental do que quatro classes `Creator` vazias (`BancoPovoProcessorCreator`, etc.). Caso na Parte 4 algum setor exija injeção de dependências específicas na construção (ex.: repositório de CBO exclusivo no `PATProcessorCreator`), promove-se apenas o necessário para *Factory Method* GoF, mantendo a nomenclatura correta na documentação UML.

### 3.3 Template Method (GoF — Comportamental) [Prioritário]
- **Problema real:** Garantir que todo registro de atendimento nos 4 setores execute invariavelmente a mesma espinha dorsal de segurança, validação de CNPJ, transação atômica, auditoria e publicação de evento, permitindo especializar apenas regras setoriais.
- **Componentes participantes:** `AbstractAttendanceProcessor` (define o método template final `register()` com os 15 passos da Seção 13.3) e as especializações `BancoPovoAttendanceProcessor` (regras `BP02/BP03`, ordem cronológica `BP06 <= BP07 <= BP08`), `PATAttendanceProcessor` (`PT10 <= PT11`, vínculo CBO), `SebraeAttendanceProcessor` (cálculo automático de `SB09`) e `ProconAttendanceProcessor` (marcação automática de sigilo `RNF17` e bloqueio de campos fora do escopo reduzido).

### 3.4 Composite (GoF — Estrutural) [Complementar Essencial]
- **Problema real:** `RF39` exige que os campos específicos de cada setor e suas obrigatoriedades condicionais (ex.: `BP03` obrigatório *se* `BP01 in ['Aprovada', 'Liberada']` *e* `BP03 <= BP02`) venham de configuração no banco, sem usar `eval()` inseguro.
- **Componentes participantes:** `ValidationRule` (Componente), folhas `RequiredFieldRule`, `PositiveNumberRule`, `AllowedValuesRule`, `MaxFieldRefRule`, `DateComparisonRule`, e compostos `AllOfRule`, `AnyOfRule` e `ConditionalRule` construídos a partir do JSON declarativo de `CampoSetor`.

### 3.5 Adapter (GoF — Estrutural) [Prioritário]
- **Problema real:** Desacoplar o domínio e a orquestração do Assistente GAFIA do formato HTTP/JSON proprietário da API do Ollama (`/api/chat`) e permitir papéis distintos para dois modelos locais (`RNF12`).
- **Componentes participantes:** `OllamaClient` (cliente HTTP reutilizável com timeout), `QwenAdapter` (adapta `qwen2.5:1.5b` para a interface `IntentClassifier` / *function calling*) e `LlamaAdapter` (adapta `llama3.2:3b` para a interface `ResponseGenerator`).

### 3.6 Façade (GoF — Estrutural) [Prioritário]
- **Problema real:** Evitar que as Views do DRF conheçam detalhes de orquestração multi-etapas.
- **Componentes participantes:**
  - `AssistantFacade`: coordena autorização RBAC → `QwenAdapter` → `IndicatorFacade` → `LlamaAdapter` → `AuditService`.
  - `IndicatorFacade`: coordena verificação de escopo (`RN06`, `RN08`, `RN15`) → seleção do catálogo (`RF11`, `RF12`) → execução das `IndicatorStrategy`.
  - `ReportFacade`: coordena obtenção de indicadores autorizados → `ReportBuilder` → geração do binário PDF.

### 3.7 Observer (GoF — Comportamental) [Prioritário]
- **Problema real:** Atender `RF20` e `RN18` (atualização automática dos gráficos quando novos atendimentos são gravados) sem acoplar o processador de atendimento à camada de dashboards e sem introduzir Redis/RabbitMQ/Celery.
- **Componentes participantes:** `Django Signals` customizados (`attendance_registered`, `indicator_config_changed`) disparados **exclusivamente dentro de `transaction.on_commit()`**, observados por um controlador leve de versão/timestamp de atualização por setor (consumido pelos painéis abertos via Server-Sent Events ou *polling* controlado com `If-None-Match` / timestamp).
- **Salvaguarda:** A auditoria obrigatória é persistida **dentro** da transação principal, nunca delegada ao Observer pós-commit.

### 3.8 Builder e Decorator (GoF — Criacional e Estrutural) [Complementares]
- **Builder:** `SectorReportBuilder` e `CrossIndicatorsReportBuilder` montam cabeçalho institucional (Prefeitura de Iracemápolis), metadados de filtro, cartões-resumo, gráficos/tabelas e rodapé de rastreabilidade/sigilo (`RN22`) passo a passo a partir dos DTOs já calculados pelo `IndicatorFacade`.
- **Decorator:** `@measure_and_guard_ai_call` envolve as chamadas aos adaptadores do Ollama para medir latência (`RNF14`), aplicar políticas uniformes de timeout/erro amigável e registrar métricas operacionais sem poluir a lógica do `AssistantFacade` e sem jamais contornar permissões.

---

## 4. Padrões Não Selecionados ou Restritos e Justificativas

| Padrão GoF | Decisão | Justificativa Técnica |
| --- | --- | --- |
| **Abstract Factory** | **Não selecionado (Descartado)** | Nos Diagramas legados (`image10.png`), tentou-se criar uma `AbstractFactory` cruzando perfis e setores, mas o **PROCON não possui indicadores próprios** (geraria produtos nulos/inválidos violando `LSP`) e combiná-la com `Factory Method` + `Strategy` seria sobre-engenharia redundante. |
| **Singleton** | **Não selecionado (Proibido manualmente)** | No diagrama legado (`image7.png` / `image10.png`) havia `<<Singleton>> ConexaoBD` e `Configuracao`. No Django, conexões com PostgreSQL já são gerenciadas por thread/request pelo pool nativo do framework (`CONN_MAX_AGE`) e configurações ficam em `django.conf.settings`. Singletons manuais causam vazamento de estado em testes e concorrência. |
| **Iterator** | **Uso apenas nativo da linguagem** | `QuerySet.iterator()`, generators Python e paginação nativa do DRF já resolvem iteração eficiente sobre registros sem classes `Iterator` artificiais. |
