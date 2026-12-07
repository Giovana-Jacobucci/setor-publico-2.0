# Termo de Entrega Técnica — SIGDEI

- **Projeto:** SIGDEI — Sistema de Gestão do Departamento de Desenvolvimento Econômico (Prefeitura Municipal de Iracemápolis/SP)
- **Equipe:** GAFIA — Sistemas de Informação — Fundação Hermínio Ometto (FHO)
- **Versão Candidata:** `1.0.0-rc.1`
- **Pacote de Distribuição:** `releases/sigdei-1.0.0-rc.1.zip` (`SHA-256: 204ccb5689613bebfc0fcc457c1b2b32c8294990ecc50bc09432531efd8dca59`)
- **Escopo Entregue:** Autenticação JWT e 3 perfis (`Secretário`, `Gestor`, `Colaborador`), empresas e CNPJ numérico/alfanumérico, atendimentos com formulário dinâmico configurável e PROCON restrito, 26 indicadores setoriais + 4 cruzados (`IC-01..IC-04`) em 4 views PostgreSQL, dashboards Chart.js locais, relatórios PDF ReportLab e Assistente GAFIA (`qwen2.5:1.5b` + `llama3.2:3b` via Ollama).
- **Evidências:** `83` testes automatizados em PostgreSQL 16 (após inclusão dos 4 testes da Parte 9), backup/restauração verificados e avaliação real Ollama (`22` cenários).
- **Observação:** Esta entrega constitui pacote técnico e acadêmico **pronto para implantação condicionada** à definição do servidor/rede/certificado da Prefeitura (não substitui aceite institucional).

---
- **Responsável pela entrega:** \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_
- **Responsável pelo recebimento:** \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_
- **Data:** \_\_\_\_/\_\_\_\_/\_\_\_\_\_\_\_\_
- **Observações:** \_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_\_
