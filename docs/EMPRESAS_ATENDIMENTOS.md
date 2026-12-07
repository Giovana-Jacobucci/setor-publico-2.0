# Módulo Operacional: Empresas, CNPJ, Atendimentos e Histórico — SIGDEI (Parte 4)

## 1. Cadastro Centralizado de Empresas e Validação de CNPJ
- Implementado em [`sector/cnpj.py`](../sistema/backend/sector/cnpj.py) e [`sector/services/company_service.py`](../sistema/backend/sector/services/company_service.py).
- Normalização: remove apenas `.`, `-`, `/`, espaços e converte letras ASCII para maiúsculas, preservando zeros à esquerda e rejeitando caracteres inválidos.
- Validação oficial da Receita Federal: suporta CNPJ numérico e alfanumérico (`[A-Z0-9]{12}[0-9]{2}`) usando `ord(char) - 48` no cálculo módulo 11 dos 2 dígitos verificadores.
- Prevenção de duplicidade e concorrência: `UNIQUE(cnpj)` no PostgreSQL, `select_for_update()` + savepoint com captura de `IntegrityError` dentro de `transaction.atomic()`.

## 2. Fluxo Transacional de Atendimentos (Template Method + Factory + Strategy + Composite)
- **Fachada:** [`AttendanceService`](../sistema/backend/sector/services/attendance_service.py) com Decorator `@monitor_operational_step`.
- **Fábrica:** [`AttendanceProcessorFactory`](../sistema/backend/sector/factories/attendance_factory.py) seleciona o processador pelo código oficial do setor resolvido no backend (`RN23`).
- **Template Method:** [`BaseAttendanceProcessor`](../sistema/backend/sector/processors/base.py) executa a sequência fixa de validação de ator/setor, núcleo comum, CNPJ, campos configurados, estratégia setorial, transação atômica (`Empresa` + `Atendimento` + `ValorCampoAtendimento` + `AuditoriaSeguranca`), e publicação pós-commit.
- **Motor Declarativo (Composite):** [`DynamicFieldValidator`](../sistema/backend/sector/validators/field_validator.py) + [`condition_evaluator.py`](../sistema/backend/sector/validators/condition_evaluator.py) avaliam `condicao_obrigatoria` e `validacao` de `CampoSetor` com lista fechada de operadores.
- **Observer Pós-Commit:** [`DomainEventBus`](../sistema/backend/sector/events/publisher.py) publica `AttendanceRegistered` via `transaction.on_commit(...)` para [`OperationalTelemetryHandler`](../sistema/backend/sector/events/handlers.py).

## 3. Histórico Compartilhado e Proteção do PROCON
- Implementado em [`CompanyHistoryService`](../sistema/backend/sector/services/company_history_service.py).
- Retorna apenas `id`, `data_atendimento`, `setor_codigo`, `setor_nome`, `tipo_atendimento` e `desfecho` (`RF41`).
- Registros do `PROCON` são excluídos no PostgreSQL antes da montagem de histórico, avisos (`RF31`), contagens e paginação para qualquer usuário que não seja `Secretário` nem lotado no `PROCON` (`RNF17`, `RN22`).

## 4. Endpoints da API REST (`/api/v1/`)
- `GET /api/v1/empresas/` — listagem segregada de empresas autorizadas.
- `GET /api/v1/empresas/consultar/?cnpj=...` — consulta síncrona por CNPJ com aviso e histórico autorizado.
- `GET /api/v1/empresas/<id>/historico/` — linha do tempo paginada compartilhada.
- `GET /api/v1/atendimentos/configuracao/` — contrato dinâmico do formulário único (`RF39`).
- `GET, POST /api/v1/atendimentos/` — listagem segregada e registro transacional (com `Idempotency-Key` opcional).
- `GET /api/v1/atendimentos/<id>/` — detalhamento somente leitura com proteção setorial e PROCON.
