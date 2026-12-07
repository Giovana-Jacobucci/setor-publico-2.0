# Requisitos de Infraestrutura e Hardware — SIGDEI

## 1. Ambiente Efetivamente Testado (Referência Real)
- **Sistema Operacional:** Windows 11 Business 64 bits (`10.0.26300`).
- **Processador:** Intel Core i5-1135G7 @ 2.40 GHz (4 núcleos / 8 threads).
- **Memória RAM:** 16 GB.
- **Armazenamento dos modelos Ollama:** `qwen2.5:1.5b` (`986 MB`) + `llama3.2:3b` (`2,0 GB`) = ~`3,0 GB` em disco.
- **Latências reais medidas em CPU (sem GPU dedicada):** mediana `28,85 s`, p95 `46,50 s`, máximo `71,60 s` (timeout de 60 s no gerador em pergunta aberta extensa).

## 2. Faixas de Recursos
- **Mínimo para iniciar a aplicação (sem GPU / IA sob demanda):** 4 vCPUs, 8 GB RAM (execução sequencial com `OLLAMA_MAX_CONCURRENT_REQUESTS=1`), 20 GB SSD livres.
- **Recomendado para demonstração e operação departamental em CPU:** 4+ núcleos / 8+ threads, **16 GB RAM**, 40 GB SSD (mantém PostgreSQL 16 + Django + alternância de `qwen2.5:1.5b` e `llama3.2:3b` sem esgotamento de memória).
- **Recomendado para baixa latência na IA (< 5–10 s):** GPU dedicada com **>= 6 GB VRAM** (permite manter ambos os modelos em VRAM ou troca rápida sem gargalo de CPU). *Nota: o equipamento definitivo da Prefeitura ainda não está definido (`PENDENCIAS_IMPLANTACAO.md`).*

## 3. Portas de Rede (Referência)
- `80`/`443`: HTTP/HTTPS via proxy reverso (exposto apenas na LAN da Prefeitura).
- `8000`: Backend Django WSGI (bind `127.0.0.1`).
- `5432`: PostgreSQL 16 (acesso restrito ao backend e administração).
- `11434`: Ollama local (bind `127.0.0.1`, proibido expor à rede municipal).
