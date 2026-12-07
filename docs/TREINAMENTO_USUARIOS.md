# Plano de Treinamento de Usuários — SIGDEI

> **Nota:** Este material prepara o treinamento institucional por perfil em ambiente isolado de demonstração (`seed_demo`); o treinamento presencial ainda não foi realizado com os servidores da Prefeitura.

## 1. Trilha por Público-Alvo
- **Secretário (60 min):** Login, 1º acesso, gestão de usuários, configuração global de painéis, visão estratégica `IC-01..04`, sigilo PROCON e Assistente GAFIA.
- **Gestores (45 min):** Consulta de usuários do setor, configuração do painel setorial, leitura de gráficos (`bar`/`line`/`doughnut`), exportação PDF e Assistente GAFIA.
- **Colaboradores (45 min):** Consulta de CNPJ (numérico/alfanumérico), cadastro inicial de empresa, histórico compartilhado, formulário dinâmico setorial e validações.
- **Responsável Técnico (60 min):** Instalação, variáveis `.env`, `bootstrap_secretario`, scripts de inicialização/diagnóstico, backup/restauração PostgreSQL e monitoramento do Ollama.

## 2. Exercício Prático (Ambiente `seed_demo`)
Reproduzir o ciclo completo da empresa fictícia `11.222.333/0001-81` (`SEBRAE` → `Banco do Povo` → `PAT` + `PROCON`) e conferir `IC-01=100%`, `IC-02=15`, `IC-03=1`, `IC-04=100%`.
