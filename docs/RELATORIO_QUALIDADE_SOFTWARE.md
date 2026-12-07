# Relatório de Qualidade de Software — SIGDEI (Parte 8)

## 1. Diagnóstico Inicial e Ambiente
- **Stack verificada:** Python `3.14.10`, Django `5.2.18`, DRF `3.18.3`, PostgreSQL `16.16`, Ollama `0.40.16` (`qwen2.5:1.5b` + `llama3.2:3b`), `psycopg 3.3.9`, `reportlab 5.1.0`, `requests 2.34.2`.
- **Hardware de auditoria:** Intel Core i5-1135G7 (4C/8T), 16 GB RAM, Windows 11 Business 64-bit.
- **Verificações iniciais:** `pip check` sem quebras; `0` ocorrências de `innerHTML`/`eval` no frontend; `0` referências ativas a escopo legado (`llamaindex`, `n8n`, `IC-05..12`, `oficio`, `projeto_id`, `tarefa_id`).

## 2. Defeitos Identificados e Tratamento
- **P0 (Críticos):** `0` encontrados.
- **P1 (Altos):** `2` encontrados e **validados após correção**:
  - `DEF-04`: Roteamento de perguntas de indicadores para `PERGUNTA_GERAL` e `all(...)` em sinônimos de `intent_validator.py`.
  - `DEF-05`: Pré-filtro determinístico anti-SQLi/PROCON/escalonamento executava apenas no fallback, não antes de `QwenAdapter`.
- **P2 (Médios):** `2` encontrados e **validados após correção** (`DEF-01` dependências `reportlab`/`requests` ausentes em `requirements.txt`; `DEF-02` app `reports` ausente no CI `.github/workflows/django.yml`).
- **P3 (Baixos):** `1` identificado (`DEF-03` acessibilidade: `:focus-visible` adicionado ao `style.css`; landmarks `<main>`/`<h1>` em 3 páginas secundárias registrados para revisão visual).

## 3. Cobertura de Código e Suíte Automatizada
- **Suíte Django em PostgreSQL real (`test_sigdei`):** `79` testes (`users`, `sector`, `reports`, `ai_docs`, incluindo `test_parte8_audit.py`).
- **Medição de cobertura por linha (`trace.Trace`):**
  - `users`: `858/1834` (`46,8%`)
  - `sector`: `2183/6000` (`36,4%`)
  - `reports`: `424/790` (`53,7%`)
  - `ai_docs`: `509/1750` (`29,1%`)
  - `app`: `53/348` (`15,2%`)
  - **Total observado:** `4027/10722` (`37,6%`) — abaixo da meta técnica sugerida de `80%` (nota: `trace.Trace` subestima código multi-linha/decorators e `coverage.py` não está instalado na `.venv`).

## 4. Riscos Residuais
1. **RNF14 / CPU local:** Latência mediana de `28,85 s` para Ollama em CPU sem GPU; recomenda-se definir o teto oficial da equipe ou provisionar GPU/servidor dedicado.
2. **E2E visual em navegador:** Não executado por indisponibilidade do servidor MCP `chrome_devtools` neste ambiente.
3. **Recuperação por pergunta de segurança:** Risco inerente à baixa entropia de respostas memorizadas pelo usuário, mitigado por hash + `rate limiting` + token único de 5 minutos.
4. **Pendências institucionais (`PEND-04`, `PEND-06`, `PEND-07`):** Aguardam validação da equipe/cliente.
