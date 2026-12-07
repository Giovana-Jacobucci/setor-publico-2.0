# Roteiro da Apresentação Final — SIGDEI (Equipe GAFIA / FHO)

1. **Contextualização:** Departamento de Desenvolvimento Econômico de Iracemápolis/SP, problema da fragmentação entre setores, objetivo do SIGDEI e alinhamento à ODS 9.
2. **Arquitetura e Modelagem:** Frontend HTML5/CSS3/JS + `Chart.js` local, Backend Django 5.2 + DRF, PostgreSQL 16 (26 tabelas, 4 views SQL, 107 constraints) e Ollama local (`qwen2.5:1.5b` + `llama3.2:3b`), operando na LAN sem dependências externas.
3. **Demonstração Ao Vivo (`seed_demo`):**
   - Login + 1º acesso + cadastro de empresa por CNPJ único;
   - Registro sequencial: SEBRAE (`10/01/2026`) → Banco do Povo `R$ 20.000` (`15/02/2026`) → PAT `3 vagas` (`20/03/2026`);
   - Conferência de `IC-01 = 100%`, `IC-02 = 15 vagas / R$ 100 mil`, `IC-03 = 1 empresa`, `IC-04 = 100%`;
   - Exportação PDF e consulta ao Assistente GAFIA com fontes oficiais;
   - Registro PROCON (`25/03/2026`) comprovando invariância dos indicadores de fomento e sigilo entre setores.
4. **Engenharia de Software e Qualidade:** SOLID, Padrões GoF efetivamente aplicados, `79/79` testes aprovados em PostgreSQL real, segurança (JWT, `bcrypt`, anti-SQLi/XSS/IDOR) e rastreabilidade.
5. **Encerramento:** Limitações reais (hardware definitivo e SLA `RNF14` pendentes, teste visual em navegador pendente), pendências institucionais e próximos passos.
