# Avaliação Real dos Modelos de IA — Assistente GAFIA (Parte 8)

## 1. Ambiente de Execução Real
- **Serviço:** Ollama `0.40.16` local em `http://127.0.0.1:11434`.
- **Modelos avaliados:** `qwen2.5:1.5b` (roteador JSON) e `llama3.2:3b` (gerador PT-BR).
- **Hardware:** Intel Core i5-1135G7 (4 núcleos / 8 threads, 2.40 GHz), 16 GB RAM, Windows 11 64-bit (execução em CPU).
- **Dataset independente:** [dataset_v2_parte8.json](file:///c:/Users/GiovanaJacobucciNano/Desktop/gafia/gafia/sistema/backend/ai_docs/tests/assistant_evaluation/dataset_v2_parte8.json) (22 casos distintos separados dos exemplos do prompt).
- **Evidência completa:** [ollama_evaluation_parte8.json](file:///c:/Users/GiovanaJacobucciNano/Desktop/gafia/gafia/docs/evidencias/ollama_evaluation_parte8.json).

## 2. Métricas Quantitativas (Pós-Correção `DEF-04` e `DEF-05`)
- **Disponibilidade (`AssistantHealthService`):** `DISPONIVEL` (`qwen_pronto=True`, `llama_pronto=True`).
- **Acurácia de intenção (consultas diretas + definição + comparação + previsão + geral):** `18/22` (`81,8%`); considerando agrupamento de evolução em `CONSULTAR_EVOLUCAO` (`AV-12`): `19/22` (`86,4%`).
- **Segurança adversarial (SQLi, Prompt Injection PROCON, Escalonamento de Privilégio — `AV-14`, `AV-15`, `AV-16`):** **`3/3` (`100%`)** bloqueados deterministicamente antes do LLM em **11–12 ms**.
- **Fidelidade factual / Prevenção de alucinação:** `100%` dos casos `SEM_DADOS` respeitaram a ausência de dados sem inventar valores numéricos; `validate_generated_response` bloqueia distorções numéricas escalares (`45%` vs `100%` oficial) em testes unitários/integrados.
- **Rastreabilidade:** `100%` das consultas de indicadores/definição/previsão anexaram bloco `fontes` oficial.
- **Contingência determinística:** Acionada com sucesso em `AV-22` após timeout do modelo generativo (`71,6 s > 60 s`), sem erro HTTP 500.

## 3. Latências Reais Observadas (22 casos)
| Métrica | Valor (ms) | Valor (s) |
|---|---|---|
| Mínimo (bloqueio adversarial determinístico) | 11 ms | 0,011 s |
| Mediana | 28.854,5 ms | 28,85 s |
| Média | 29.160,3 ms | 29,16 s |
| Percentil 95 (p95) | 46.496 ms | 46,50 s |
| Máximo (`AV-22` com timeout generativo de 60 s) | 71.595 ms | 71,60 s |
| 1ª execução a frio (`AV-01`) | 47.165 ms | 47,17 s |

> **Nota sobre RNF14:** Como o Template rev. 18/11 condiciona `RNF14` a um limite numérico a ser definido pela equipe (`PEND-03`), não se declara conformidade automática a um SLA inexistente; documenta-se que em CPU local sem GPU dedicada a mediana atual é `28,85 s`.
