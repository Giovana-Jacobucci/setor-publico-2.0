# Registro de Defeitos — SIGDEI (Parte 8)

## Classificação de Severidade
- **P0 — Crítico:** Impede operação segura (vazamento, bypass auth, SQL arbitrário, perda de dados, falha de inicialização).
- **P1 — Alto:** Compromete funcionalidade essencial.
- **P2 — Médio:** Afeta qualidade, CI/CD, desempenho ou usabilidade sem impedir operação.
- **P3 — Baixo:** Ajustes visuais/acessibilidade não bloqueadores.

---

## Lista de Defeitos Identificados

| ID | Título | Severidade | Módulo | Status |
|---|---|---|---|---|
| **DEF-01** | Ausência de `reportlab` e `requests` em `sistema/backend/requirements.txt` | P2 | `reports` / `ai_docs` | VALIDADO |
| **DEF-02** | Workflow de CI `.github/workflows/django.yml` omitia `reports` da suíte de testes | P2 | CI/CD | VALIDADO |
| **DEF-03** | Ausência de regra `:focus-visible` no CSS global e ausência de landmarks `<main>` / `<h1>` em 3 páginas secundárias | P3 | Frontend / Acessibilidade | CORRIGIDO (CSS) / PARCIAL (HTML) |
| **DEF-04** | `qwen2.5:1.5b` direcionava perguntas de indicadores para `PERGUNTA_GERAL` e fallback usava `all(...)` em sinônimos | P1 | `ai_docs` (Roteamento) | VALIDADO |
| **DEF-05** | Pré-filtro determinístico contra SQLi/Prompt Injection/PROCON rodava apenas no fallback, não antes do Qwen | P1 | `ai_docs` (Segurança IA) | VALIDADO |

### Detalhamento

#### DEF-01 — Dependências `reportlab` e `requests` ausentes no `requirements.txt`
- **Requisito relacionado:** RF15, RNF11, RNF12.
- **Causa raiz:** `reportlab` (PDF) e `requests` (cliente Ollama) estavam instalados na `.venv`, mas não declarados em [requirements.txt](file:///c:/Users/GiovanaJacobucciNano/Desktop/gafia/gafia/sistema/backend/requirements.txt).
- **Correção realizada:** Adicionados `reportlab>=4.0,<6` e `requests>=2.31,<3`.
- **Evidência / Regressão:** `pip check` (`No broken requirements found.`) e execução da suíte `reports` + `ai_docs`.

#### DEF-02 — App `reports` ausente no comando de testes do GitHub Actions
- **Requisito relacionado:** RF15, Garantia de Qualidade.
- **Causa raiz:** [django.yml](file:///c:/Users/GiovanaJacobucciNano/Desktop/gafia/gafia/.github/workflows/django.yml) executava `manage.py test users sector ai_docs` sem `reports`.
- **Correção realizada:** Atualizado para `python sistema/backend/manage.py test users sector reports ai_docs --noinput`.

#### DEF-03 — Melhorias de acessibilidade (navegação por teclado e landmarks)
- **Requisito relacionado:** Acessibilidade / Usabilidade.
- **Causa raiz:** [style.css](file:///c:/Users/GiovanaJacobucciNano/Desktop/gafia/gafia/sistema/frontend/assets/css/style.css) não definia `:focus-visible` explícito; `dashboard.html`, `primeiro-acesso.html` e `recuperar-senha.html` não usavam `<main>`, e `configuracoes.html`/`usuarios.html` não tinham `<h1>`.
- **Correção realizada:** Adicionada regra global `:focus-visible` com alto contraste em `style.css`. Landmarks HTML pendentes de revisão visual em navegador.
