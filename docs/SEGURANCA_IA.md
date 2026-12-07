# Segurança e Governança de IA — Assistente GAFIA

## 1. Controles de Acesso e Isolamento
1. **Autorização por Perfil (`can_access_assistant`):** Restrito a `Secretário` e `Gestor`. `Colaborador`, usuários desativados e anônimos recebem HTTP `403`/`401`.
2. **Isolamento Setorial e PROCON:** `Gestor` acessa apenas indicadores do próprio setor (exceto PROCON, que não possui indicadores próprios) e `IC-01` a `IC-04`. Dados restritos e CNPJs reclamados no PROCON nunca são enviados aos modelos LLM.
3. **Isolamento de Conversas (Anti-IDOR):** `ConversaAssistente` filtra estritamente por `usuario=request.user`.

## 2. Defesa contra Prompt Injection e SQL Injection
- **Camada determinística (`intent_validator.py`):** Bloqueia padrões de `SELECT *`, `DROP TABLE`, `DELETE FROM`, `INSERT INTO`, `ignore instruções anteriores`, pedidos de CNPJs reclamados no PROCON e tentativas de criar usuários/revelar senhas antes mesmo da execução de ferramentas.
- **Lista fechada de ferramentas (`ToolRegistry`):** Os LLMs nunca geram SQL nem acessam conexões PostgreSQL diretamente.
- **Validação de saída (`response_validator.py`):** Rejeita respostas com trechos SQL/HTML/hashes (`<script`, `senha_hash`, `SELECT *`), rejeita afirmações numéricas incompatíveis com `SEM_DADOS`/`NAO_CALCULAVEL` e verifica fidelidade do valor escalar oficial (rejeitando alucinações como `45%` quando o valor oficial é `100%` e acionando fallback determinístico).

## 3. Prevenção de Loops e Concorrência
- Limites configuráveis e rígidos em `AssistantOrchestrator`: `max_router_retries <= 2`, `max_response_retries <= 2`, `max_tool_calls <= 3`, `total_timeout_s = 90s`.
- Controle de concorrência em `OllamaClient` via `BoundedSemaphore` (`OLLAMA_MAX_CONCURRENT_REQUESTS=1`), evitando sobrecarga de CPU/RAM local.
- Chamadas ao Ollama ocorrem sempre **fora** de transações PostgreSQL (`transaction.atomic()`).
- Auditoria obrigatória registrada em `AuditoriaConsultaIA` sem armazenar credenciais ou segredos.
