# Arquitetura de Software — SIGDEI (Monólito Modular em Camadas)

> **Nota Metodológica:** Os diagramas UML (em formato **PlantUML**) e estruturas descritos neste documento representam a **Arquitetura Proposta** para a evolução oficial do SIGDEI a partir da Parte 2, devendo ser mantidos sincronizados com o código-fonte real até a Parte 9.

---

## 1. Estilo Arquitetural: Monólito Modular em Camadas
Respeitando a natureza do Django e o porte do Departamento de Desenvolvimento Econômico de Iracemápolis, o SIGDEI adota um **Monólito Modular em 4 Camadas Lógicas**, evitando a complexidade operacional desnecessária de microsserviços, brokers de mensageria ou orquestradores externos (`n8n`).

### 1.1 Organização Modular dos Apps Django (Alvo)
- `config/` (evolução de `app/`): Configuração central, variáveis de ambiente (`.env`), roteamento raiz, WSGI/ASGI, middlewares e saúde do sistema.
- `accounts/` (ou refatoração limpa de `users/`): Identidade, autenticação JWT (`SimpleJWT` + `bcrypt`), perfis oficiais (`Secretário`, `Gestor`, `Colaborador`), primeiro acesso, recuperação por frase de segurança e políticas RBAC.
- `companies/` (extraído de `sector/` ou submódulo coeso): Cadastro único de `Empresa` por CNPJ (numérico/alfanumérico `RNF19`), ramos de atividade (`C10`) e consulta de histórico multissetorial autorizado (`RF30`, `RF31`, `RF41`, `RNF17`).
- `attendances/` (evolução de `sector/`): Catálogo de setores, metadados de campos configuráveis (`CampoSetor`, `ValorCampoAtendimento`), processadores setoriais (`Template Method` + `Factory` + `Composite`) e eventos pós-transação (`Observer`).
- `indicators/`: Catálogo oficial de indicadores (`RF13`), configuração de painéis por setor (`RF11`, `RF12`), estratégias de consulta às **Views SQL tipadas do PostgreSQL** (`Strategy`), `IndicatorFacade`, geração de relatórios PDF (`ReportFacade` + `Builder`) e stream de atualização automática (`RF20`).
- `assistant/` (substituição limpa de `ai_docs/`): Orquestrador Python de IA (`AssistantFacade`), cliente e adaptadores Ollama (`QwenAdapter` para *function calling* / seleção estruturada e `LlamaAdapter` para redação contextualizada), registro fechado de funções e auditoria persistida (`RF35`, `RF36`, `RNF11`–`RNF14`).
- `audit/`: Serviço transversal e modelos de auditoria atômica de operações críticas (atendimentos registrados e consultas ao assistente de IA).

*(Os apps legados `projects/`, `oficios/` e os artefatos `gafia_docs.py` / `deploy/n8n` serão removidos na Parte 2).*

---

## 2. Responsabilidades das Quatro Camadas

| Camada | Artefatos no Projeto | Responsabilidades Exclusivas | Restrições de Dependência |
| --- | --- | --- | --- |
| **1. Apresentação** | `frontend/` (HTML5/CSS3/JS) + `views.py`, `serializers.py`, `urls.py`, `permissions.py` | Contratos HTTP/JSON, validação sintática de entrada, autenticação JWT, checagem de permissões de borda e serialização REST. | Chama apenas a **Camada de Aplicação** (Fachadas/Serviços); nunca executa regras complexas ou queries analíticas diretas. |
| **2. Aplicação** | `services.py`, `facades.py`, `use_cases.py` (`AssistantFacade`, `IndicatorFacade`, `ReportFacade`, `AttendanceRegistrationService`) | Coordenação de casos de uso, controle transacional (`transaction.atomic`), disparo de `transaction.on_commit`, invocação de auditoria e composição entre domínio e infraestrutura. | Depende da **Camada de Domínio** e de contratos/interfaces de infraestrutura (`DIP`). |
| **3. Domínio** | `domain/` (`validators.py`, `cnpj.py`, `rules.py`, `processors.py`, `strategies.py`, `events.py`, `protocols.py`) | Regras de negócio puras (`RN01`–`RN28`), validação de CNPJ (`RNF19`), composição de regras de campos (`Composite`), fluxo invariante (`Template Method`), contratos `Protocol`/`ABC` e eventos de domínio. | **Núcleo estável:** não depende de HTTP, DRF, `Request` nem de detalhes do cliente Ollama. |
| **4. Infraestrutura** | `models.py` (Django ORM), `migrations/`, `sql/views.sql`, `ollama_client.py`, `adapters.py`, `pdf_renderer.py` | Persistência relacional PostgreSQL, execução parametrizada sobre Views SQL oficiais, comunicação HTTP com Ollama (`127.0.0.1:11434`), renderização de PDFs e gravação de logs/auditoria. | Implementa as interfaces/contratos consumidos pelas camadas superiores. |

---

## 3. Fluxos Arquiteturais Principais

### 3.1 Fluxo Operacional e Gerencial (Atendimento → PostgreSQL → Dashboard/PDF)
1. **Colaborador/Gestor** informa CNPJ na tela única de Atendimento (`frontend/atendimentos.html`).
2. **API Django** consulta `EmpresaService`: normaliza/valida CNPJ (`RNF19`), retorna empresa existente, setores que já a atenderam (`RF31`) e histórico compartilhado filtrado pelas regras de sigilo do PROCON (`RF41`, `RNF17`).
3. Ao submeter o atendimento, `AttendanceRegistrationService` seleciona o processador do setor do **usuário autenticado** (`RN23`, ignorando qualquer setor adulterado no payload) e executa o **Template Method** dentro de `transaction.atomic()`:
   - Valida núcleo comum (`C01` `<= hoje`, `C11` domínio fechado) + regras **Composite** dos campos configurados do setor (`RF39`, `<= 10` obrigatórios `RNF18`);
   - Cria/vincula `Empresa` se inexistente (`RF29`, `RF30`);
   - Persiste `Atendimento`, valores específicos e registro de auditoria;
   - Agenda em `transaction.on_commit()` a publicação do evento `AttendanceRegistered` (**Observer**).
4. **Observadores** notificam conexões ativas de dashboard (via SSE ou *polling* leve com *ETag/timestamp* de última atualização) para recarregar os gráficos automaticamente (`RF20`, `RN18`).
5. **Dashboards e Relatórios PDF** consultam `IndicatorFacade`, que aciona a `IndicatorStrategy` correspondente sobre as **Views SQL tipadas do PostgreSQL**, garantindo zero divergência numérica entre tela, PDF e IA.

### 3.2 Fluxo do Assistente de Indicadores GAFIA (IA 100% Local)
1. **Secretário ou Gestor** (`RN19`; Colaborador recebe `403`) envia pergunta em linguagem natural + período para `POST /api/v1/assistente/perguntar/`.
2. `AssistantFacade` verifica permissões e obtém o catálogo de **funções/views autorizadas** para o perfil e setor do usuário (Gestor vê indicadores detalhados do seu setor + indicadores cruzados agregados `RN15`; Secretário vê todos os setores + cruzados).
3. `QwenAdapter` (`qwen2.5:1.5b` via `OllamaClient`, `temperature=0`, schema JSON estrito) atua como **Classificador de Intenção e Seletor Estruturado de Funções (*Function Calling*)**, identificando quais códigos de indicadores/views (`BP-I1`, `IC-01`, etc.) e recortes temporais respondem à pergunta.
4. O **Orquestrador Python** valida se todas as funções solicitadas pertencem ao registro fechado autorizado (`RNF11`) e consulta os dados reais no **PostgreSQL** via `IndicatorFacade` (sem jamais permitir SQL gerado por IA e sem enviar CNPJ ou razão social do PROCON — `RN22`).
5. `LlamaAdapter` (`llama3.2:3b` via `OllamaClient`, `temperature=0`) atua como **Gerador de Resposta Contextualizada**, redigindo a explicação em português estritamente sobre os números oficiais retornados pelas views.
6. O Orquestrador valida os números/fontes na resposta, grava atomicamente o log de auditoria (`pergunta`, `resposta`, `usuario`, `perfil`, `periodo`, `views_consultadas`, `latencia_ms`, `timestamp` — `RF36`, `US29`) e devolve ao usuário o texto + metadados de rastreabilidade.

---

## 4. Arquitetura do Banco de Dados PostgreSQL

### 4.1 Entidades Relacionais Nucleares
- `setores`: `id_setor`, `codigo` (`BP`, `PAT`, `SEBRAE`, `PROCON`), `nome`, `possui_indicadores_proprios`, `participa_fomento_cruzado`.
- `usuarios`: `id_usuario`, `matricula` (`UNIQUE`), `nome`, `funcao`, `nivel_acesso` (`CHECK IN ('Secretário', 'Gestor', 'Colaborador')`), `id_setor` (`FK PROTECT`, nulo apenas para `Secretário`), `senha_hash`, `primeiro_acesso`, `pergunta_seguranca`, `resposta_seguranca_hash`, `ativo` (`BOOLEAN DEFAULT TRUE`), `criado_em`.
- `ramos_atividade` (ou Enum tipado): catálogo das 14 vocações econômicas oficiais (`C10`).
- `cbo_ocupacoes`: catálogo simplificado de ocupações CBO (`PT03`).
- `empresas`: `id_empresa`, `cnpj` (`CHAR(14) UNIQUE`), `razao_social`, `id_ramo_atividade` (`FK` / `ENUM`), `criado_em` (**sem CEP, bairro ou número** — Decisão 6.5).
- `campos_setor` (Metadados de Configuração — `RF39`): `id_campo`, `id_setor` (`FK`), `codigo` (ex.: `BP01`, `PT02`, `SB04`, `PC01`), `rotulo`, `tipo_dado` (`ENUM`, `NUMERO`, `MOEDA`, `INTEIRO`, `DATA`, `BOOLEANO`, `FK_CBO`), `obrigatorio_base`, `regra_condicional_json` (interpretada pelo padrão **Composite**, sem `eval`), `dominio_valores_json`, `ordem`, `ativo`.
- `atendimentos`: `id_atendimento`, `data_atendimento` (`CHECK <= CURRENT_DATE`), `id_colaborador` (`FK PROTECT`), `id_setor` (`FK PROTECT`), `id_empresa` (`FK PROTECT`), `desfecho` (`CHECK IN (...)`), `cnpj_restrito_procon` (`BOOLEAN` derivado/garantido para sigilo `RNF17`), `criado_em`.
  *(Nota Arquitetural para Performance de Views SQL: Os campos que alimentam diretamente fórmulas matemáticas de indicadores e joins temporais — ou colunas tipadas indexadas acompanhadas de `valores_atendimento_campo` validado por `campos_setor` — serão estruturados na Parte 2 de modo que as Views SQL do PostgreSQL tenham tipagem forte, índices eficientes e zero cast frágil).*
- `catalogo_indicadores` (`RF13`): `id_indicador`, `codigo` (`BP-I1`..`IC-04`), `nome`, `id_setor` (`NULL` para cruzados), `tipo_dado` (`NUMERO`, `TEMPO_MINUTOS`, `TEMPO_DIAS`, `PORCENTAGEM`), `tipo_grafico` (`BARRAS`, `LINHA`, `DONUT`), `formula_descricao`, `view_origem`, `ativo`.
- `configuracao_painel_setor` (`RF11`, `RF12`): `id_config`, `id_setor`, `id_indicador`, `ordem_exibicao`, `exibir_ativo`, `atualizado_por`, `atualizado_em`.
- `auditoria_eventos` e `auditoria_consultas_ia` (`RF36`, `US29`): trilha imutável de operações e consultas realizadas no assistente.

### 4.2 Camada de Views SQL Tipadas (`RNF11`, Seção 17)
Todas as métricas oficiais residirão em Views SQL parametrizáveis por período/setor no PostgreSQL, agrupadas por escopo:
- `vw_ind_banco_povo_*` (`BP-I1` a `BP-I9`)
- `vw_ind_pat_*` (`PT-I1` a `PT-I9`)
- `vw_ind_sebrae_*` (`SB-I1` a `SB-I8`)
- `vw_ind_cruzados_fomento` (`IC-01`, `IC-02`, `IC-03`, `IC-04` — excluindo estritamente o PROCON conforme `RN28`)
- `vw_trilha_empresas_multissetoriais` (`RF34` — sequência cronológica de setores de fomento por empresa, sem expor reclamações do PROCON `RN22`).

---

## 5. Restrições de Segurança e Conformidade LGPD
1. **Autenticação e Senhas:** `bcrypt` com salt único para `senha_hash` e `resposta_seguranca_hash`; bloqueio de login e revogação lógica imediata para `ativo=False`; rate-limiting nos endpoints públicos (`/login/` e `/recuperar-senha/*`).
2. **Autorização Server-Side Obrigatória:** Toda view DRF e toda consulta de fachada valida `request.user.nivel_acesso` e `request.user.id_setor_id`. Nenhum parâmetro `id_setor` vindo do frontend sobrepõe o setor de `Colaborador` ou `Gestor` (`RN23`, `RN08`).
3. **Sigilo PROCON na Origem (`RNF17`, `RN22`, `RN28`):**
   - No histórico por CNPJ (`RF41`), atendimentos cujo `setor.codigo == 'PROCON'` são filtrados na query SQL quando `user.nivel_acesso != 'Secretário'` e `user.setor.codigo != 'PROCON'`.
   - Nenhuma View SQL exposta ao `AssistantFacade` ou ao `CrossIndicatorsReportBuilder` projeta `cnpj` ou `razao_social` vinculado ao PROCON.
4. **Isolamento de IA:** Timeout configurável (`RNF14`), validação de schema JSON de saída dos adaptadores Ollama e descarte de qualquer tentativa de *prompt injection*.

---

## 6. Diagramas UML Preliminares — Arquitetura Proposta (PlantUML)

### 6.1 Diagrama de Componentes e Camadas (Arquitetura Proposta)
```plantuml
@startuml SIGDEI_Componentes_Arquitetura_Proposta
title SIGDEI — Arquitetura Proposta em Camadas (Monólito Modular)
skinparam componentStyle uml2

actor "Secretário / Gestor / Colaborador" as User

package "Frontend Web (HTML5 / CSS3 / JS Vanilla)" {
  [App Shell & Auth UI] as UI_Auth
  [Tela Única de Atendimento Dinâmico] as UI_Att
  [Dashboards Chart.js & PDF UI] as UI_Dash
  [Chat Assistente GAFIA] as UI_Chat
}

package "Backend Django + DRF (Monólito Modular)" {
  package "Camada de Apresentação (REST API)" {
    [Auth & Users Views/Serializers] as API_Users
    [Companies & Attendances Views] as API_Att
    [Indicators & Reports Views] as API_Ind
    [Assistant Views] as API_AI
  }

  package "Camada de Aplicação (Serviços e Fachadas)" {
    [UserManagementService] as App_Users
    [AttendanceRegistrationService] as App_Att
    [IndicatorFacade] as Fac_Ind
    [ReportFacade] as Fac_Rep
    [AssistantFacade] as Fac_AI
  }

  package "Camada de Domínio (SOLID + Padrões GoF)" {
    [CNPJValidator (RNF19)] as Dom_CNPJ
    [AttendanceProcessor (Template Method + Factory)] as Dom_Proc
    [FieldValidationRule (Composite)] as Dom_Comp
    [IndicatorStrategy (Strategy)] as Dom_Strat
    [ReportBuilder (Builder)] as Dom_Build
    [DomainEventBus (Observer)] as Dom_Obs
  }

  package "Camada de Infraestrutura" {
    [Django ORM Repositories/Models] as Inf_ORM
    [PostgreSQL Views Executor] as Inf_Views
    [QwenAdapter (IntentClassifier)] as Inf_Qwen
    [LlamaAdapter (ResponseGenerator)] as Inf_Llama
    [OllamaClient (HTTP 11434)] as Inf_Ollama
    [AuditService] as Inf_Audit
  }
}

database "PostgreSQL Oficial\n(Tabelas + Constraints + Views SQL)" as PG
node "Servidor Local Ollama\n(qwen2.5:1.5b + llama3.2:3b)" as Ollama

User --> UI_Auth
User --> UI_Att
User --> UI_Dash
User --> UI_Chat

UI_Auth --> API_Users : HTTPS / JSON (JWT)
UI_Att --> API_Att : HTTPS / JSON (JWT)
UI_Dash --> API_Ind : HTTPS / JSON + SSE/Polling
UI_Chat --> API_AI : HTTPS / JSON (JWT)

API_Users --> App_Users
API_Att --> App_Att
API_Ind --> Fac_Ind
API_Ind --> Fac_Rep
API_AI --> Fac_AI

App_Att --> Dom_CNPJ
App_Att --> Dom_Proc
Dom_Proc --> Dom_Comp
App_Att --> Dom_Obs
App_Att --> Inf_Audit

Fac_Ind --> Dom_Strat
Fac_Rep --> Fac_Ind
Fac_Rep --> Dom_Build

Fac_AI --> Inf_Qwen
Fac_AI --> Fac_Ind
Fac_AI --> Inf_Llama
Fac_AI --> Inf_Audit

Dom_Strat --> Inf_Views
App_Users --> Inf_ORM
Dom_Proc --> Inf_ORM
Inf_Audit --> Inf_ORM

Inf_ORM --> PG
Inf_Views --> PG
Inf_Qwen --> Inf_Ollama
Inf_Llama --> Inf_Ollama
Inf_Ollama --> Ollama : HTTP Local (:11434)
@enduml
```

### 6.2 Diagrama de Classes Preliminar — Domínio e Padrões GoF (Arquitetura Proposta)
```plantuml
@startuml SIGDEI_Classes_Padroes_Arquitetura_Proposta
title SIGDEI — Modelo de Classes Preliminar com Padrões GoF (Arquitetura Proposta)
skinparam classAttributeIconSize 0

enum NivelAcesso {
  SECRETARIO
  GESTOR
  COLABORADOR
}

enum CodigoSetor {
  BP
  PAT
  SEBRAE
  PROCON
}

class Setor {
  +id_setor: int
  +codigo: CodigoSetor
  +nome: str
  +possui_indicadores_proprios: bool
  +participa_fomento_cruzado: bool
}

class Usuario {
  +id_usuario: int
  +matricula: str
  +nome: str
  +funcao: str
  +nivel_acesso: NivelAcesso
  +ativo: bool
  +primeiro_acesso: bool
}

class Empresa {
  +id_empresa: int
  +cnpj: str
  +razao_social: str
  +ramo_atividade: str
}

class Atendimento {
  +id_atendimento: int
  +data_atendimento: date
  +desfecho: str
  +dados_especificos: dict
}

class CampoSetor {
  +codigo: str
  +rotulo: str
  +tipo_dado: str
  +obrigatorio_base: bool
  +regra_condicional: dict
  +dominio_valores: list
}

' --- Composite (Validação de Campos Configuráveis) ---
interface ValidationRule <<Protocol>> {
  +validate(payload: dict) : list<str>
}
class RequiredFieldRule implements ValidationRule
class PositiveNumberRule implements ValidationRule
class AllowedValuesRule implements ValidationRule
class DateComparisonRule implements ValidationRule
class AllOfRule implements ValidationRule {
  -rules: list<ValidationRule>
}
class ConditionalRule implements ValidationRule {
  -condition_field: str
  -expected_values: list
  -target_rule: ValidationRule
}

' --- Template Method + Factory (Registro de Atendimento) ---
abstract class AbstractAttendanceProcessor {
  +register(user: Usuario, data: dict) : Atendimento
  #validate_permissions(user: Usuario) : void
  #validate_common_core(data: dict) : void
  #resolve_company(cnpj: str, company_data: dict) : Empresa
  #load_and_validate_sector_fields(data: dict) : dict
  #{abstract} apply_sector_specific_rules(data: dict) : void
  #persist_and_audit(user: Usuario, empresa: Empresa, data: dict) : Atendimento
  #publish_post_commit_event(atendimento: Atendimento) : void
}

class BancoPovoAttendanceProcessor extends AbstractAttendanceProcessor
class PATAttendanceProcessor extends AbstractAttendanceProcessor
class SebraeAttendanceProcessor extends AbstractAttendanceProcessor
class ProconAttendanceProcessor extends AbstractAttendanceProcessor

class AttendanceProcessorFactory {
  +create_for_user(user: Usuario) : AbstractAttendanceProcessor
}

' --- Strategy + Façade (Indicadores) ---
interface IndicatorStrategy <<Protocol>> {
  +fetch_indicators(scope: AccessScope, period: DateRange, codes: list<str>) : list<IndicatorResult>
}
class BancoPovoIndicatorStrategy implements IndicatorStrategy
class PATIndicatorStrategy implements IndicatorStrategy
class SebraeIndicatorStrategy implements IndicatorStrategy
class CrossIndicatorStrategy implements IndicatorStrategy

class IndicatorFacade {
  +get_sector_dashboard(user: Usuario, setor_id: int, period: DateRange) : DashboardDTO
  +get_cross_indicators(user: Usuario, period: DateRange) : CrossDashboardDTO
}

' --- Adapter + Façade (Assistente IA) ---
interface IntentClassifier <<Protocol>> {
  +select_functions(question: str, catalog: list<FunctionSpec>) : ToolSelection
}
interface ResponseGenerator <<Protocol>> {
  +generate_answer(question: str, results: list<IndicatorResult>) : str
}
class OllamaClient {
  +chat_json(model: str, messages: list, timeout: float) : dict
}
class QwenAdapter implements IntentClassifier
class LlamaAdapter implements ResponseGenerator

class AssistantFacade {
  +ask(user: Usuario, question: str, period: DateRange) : AssistantResponseDTO
}

Usuario "*" --> "0..1" Setor : lotado em
Setor "1" --> "*" CampoSetor : configura
Atendimento "*" --> "1" Empresa : vinculado por CNPJ
Atendimento "*" --> "1" Setor : pertence a
Atendimento "*" --> "1" Usuario : registrado por
AttendanceProcessorFactory ..> AbstractAttendanceProcessor : instancia
AbstractAttendanceProcessor --> ValidationRule : valida com
IndicatorFacade --> IndicatorStrategy : delega
AssistantFacade --> IntentClassifier : 1. interpreta (Qwen)
AssistantFacade --> IndicatorFacade : 2. consulta views
AssistantFacade --> ResponseGenerator : 3. redige (Llama)
QwenAdapter --> OllamaClient
LlamaAdapter --> OllamaClient
@enduml
```

### 6.3 Diagrama de Sequência Preliminar — Orquestração do Assistente GAFIA (Arquitetura Proposta)
```plantuml
@startuml SIGDEI_Sequencia_Assistente_IA_Proposta
title SIGDEI — Fluxo Proposto do Assistente de Indicadores (Qwen + PostgreSQL Views + Llama)
actor "Secretário / Gestor" as Gestor
participant "AssistantView\n(DRF)" as View
participant "AssistantFacade" as Facade
participant "QwenAdapter\n(qwen2.5:1.5b)" as Qwen
participant "IndicatorFacade &\nIndicatorStrategy" as Ind
database "PostgreSQL\n(Views SQL Tipadas)" as PG
participant "LlamaAdapter\n(llama3.2:3b)" as Llama
participant "AuditService" as Audit

Gestor -> View : POST /api/v1/assistente/perguntar/\n{pergunta, inicio, fim} + JWT
View -> Facade : ask(user, pergunta, period)
Facade -> Facade : Autoriza RBAC (RN15, RN19)\ne filtra funções permitidas ao perfil/setor
Facade -> Qwen : select_functions(pergunta, funcoes_autorizadas)
Qwen --> Facade : ToolSelection {codigos_indicadores, periodo}
Facade -> Facade : Valida códigos contra registro fechado (RNF11)
Facade -> Ind : execute_selected_queries(user, codigos, period)
Ind -> PG : SELECT parametrizado nas Views SQL oficiais\n(sem CNPJ/razão social do PROCON - RN22)
PG --> Ind : Resultados determinísticos tipados
Ind --> Facade : list<IndicatorResult>
Facade -> Llama : generate_answer(pergunta, IndicatorResult[])
Llama --> Facade : Texto contextualizado em português
Facade -> Facade : Anexa metadados oficiais (setor, período, view - RF36)
Facade -> Audit : record_ai_consultation(user, pergunta, resposta, views, latencia)
Audit -> PG : INSERT INTO auditoria_consultas_ia
Facade --> View : AssistantResponseDTO
View --> Gestor : HTTP 200 {resposta, fontes, periodo}
@enduml
```
