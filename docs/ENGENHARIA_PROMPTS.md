# Engenharia de Prompts e Contratos — Assistente GAFIA

- **Versão vigente:** `v1.0-parte7` (`sistema/backend/ai_docs/prompts/prompt_versions.py`).
- **Prompt do Roteador (`router_system_prompt.txt`):**
  - Papel: classificador estrito para `qwen2.5:1.5b` (`temperature=0`, `format="json"`).
  - Intenções permitidas (`ALLOWED_INTENTS`): `CONSULTAR_INDICADOR`, `CONSULTAR_INDICADORES_SETORIAIS`, `CONSULTAR_INDICADORES_CRUZADOS`, `COMPARAR_PERIODOS`, `CONSULTAR_EVOLUCAO`, `EXPLICAR_INDICADOR`, `CONSULTAR_RESUMO`, `FAZER_PREVISAO`, `PERGUNTA_GERAL`, `ESCLARECER_PERGUNTA`, `FORA_DO_ESCOPO`, `SAUDACAO`.
  - Restrições: proibido inventar ferramentas, códigos ou datas; solicitações de SQL, alteração de dados ou CNPJs do PROCON devem ser classificadas como `FORA_DO_ESCOPO`.
- **Prompt de Resposta (`response_system_prompt.txt`):**
  - Papel: gerador de explicações gerenciais e respostas analíticas para `llama3.2:3b` (`temperature=0.2`, `num_predict=350`).
  - Fidelidade factual: proibição explícita de alterar números/unidades/períodos oficiais; projeções devem ser apresentadas como estimativas estatísticas; `IC-02` deve explicitar associação temporal sem causalidade isolada.
  - Independência controlada: em `PERGUNTA_GERAL` (sem tabela/indicador oficial), responde em português brasileiro com base conceitual/estratégica sem inventar registros do banco.
- **Exemplos (`prompt_examples.json`):** mantidos separados do dataset independente de avaliação (`ai_docs/tests/assistant_evaluation/dataset_v2_parte8.json`).
