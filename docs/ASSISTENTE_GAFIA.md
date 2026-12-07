# Assistente GAFIA — Arquitetura e Operação (SIGDEI)

## 1. Visão Geral
O **Assistente GAFIA** é o módulo conversacional do SIGDEI (`sistema/backend/ai_docs/`), implementado integralmente em Python + Django REST Framework comunicando-se com o **Ollama** local (`http://127.0.0.1:11434`), utilizando exclusivamente os modelos aprovados:
- **Roteamento de intenção e seleção de função:** `qwen2.5:1.5b` (`temperature=0`, saída JSON estrita via `QwenAdapter`).
- **Geração de resposta contextualizada e analítica:** `llama3.2:3b` (`temperature=0.2`, `num_predict=350`, via `LlamaAdapter`).

## 2. Escopo e Independência Analítica
- **Consulta oficial:** Todos os indicadores setoriais (BP, PAT, SEBRAE) e cruzados (`IC-01` a `IC-04`) são obtidos exclusivamente via `ToolRegistry` → `IndicatorFacade` → views/serviços PostgreSQL.
- **Projeção estatística (`FAZER_PREVISAO`):** Ferramenta `projetar_tendencia_indicador` calcula regressão linear simples determinística sobre a série mensal oficial autorizada, explicitando o caráter estatístico da estimativa.
- **Perguntas abertas/conceituais (`PERGUNTA_GERAL`):** Permite que o assistente responda de forma independente a dúvidas gerais, conceituais e estratégicas de desenvolvimento econômico em português brasileiro, sem alterar ou inventar registros do SIGDEI e mantendo bloqueios rígidos contra SQL arbitrário, PROCON restrito e escalonamento de privilégios.

## 3. Fluxo de Orquestração e Estados
Gerenciado por `AssistantOrchestrator` (`ai_docs/orchestrator.py`) com estados formais em `AssistantState`:
`RECEBIDA` → `VALIDANDO_USUARIO` → `CLASSIFICANDO_INTENCAO` → `VALIDANDO_PARAMETROS` → (`AGUARDANDO_ESCLARECIMENTO` | `FORA_DO_ESCOPO` | `EXECUTANDO_FERRAMENTA` | `GERANDO_RESPOSTA`) → `VALIDANDO_RESPOSTA` → `REGISTRANDO_AUDITORIA` → `CONCLUIDA` / `CONTINGENCIA`.

## 4. Memória Conversacional e Isolamento
- Persistência em PostgreSQL (`conversas_assistente` e `mensagens_assistente`) vinculada estritamente ao `id_usuario` autenticado (`ConversaAssistente.usuario`).
- Um usuário jamais acessa conversas de outro usuário (isolamento horizontal validado).

## 5. Contingência e Resiliência (RNF12 / RNF15)
- Se o Ollama estiver offline, lento ou retornar saída inválida após limite controlado de tentativas (`OLLAMA_MAX_ROUTER_RETRIES`, `OLLAMA_MAX_RESPONSE_RETRIES`), o sistema aciona `deterministic_classify_fallback` e `build_deterministic_response`, preservando os dados oficiais e mantendo todos os módulos operacionais do SIGDEI funcionando normalmente.
