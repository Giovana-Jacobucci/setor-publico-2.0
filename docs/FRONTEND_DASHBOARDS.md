# Arquitetura Frontend, Dashboards e Gráficos — SIGDEI (Parte 6)

## 1. Estrutura Modular (`sistema/frontend/`)
- **Biblioteca local de gráficos (`assets/vendor/chart.umd.min.js`):** Chart.js hospedado localmente para funcionamento offline na rede interna da Prefeitura, sem dependência obrigatória de CDN externa.
- **Núcleo (`assets/js/`):**
  - `api-client.js`: cliente REST centralizado com renovação automática de JWT em `401`, logout real e guarda `requireAuth`.
  - `core/formatters.js`: formatação monetária `R$ 100.000,00`, datas BR (`DD/MM/AAAA`), percentuais e rótulos de status (`OK`, `PROVISORIO`, `SEM_DADOS`, `NAO_CALCULAVEL`, `BLOQUEADO`).
  - `core/events.js`: barramento **Observer** client-side (`SIGDEI_EVENTS`).
- **Gráficos (`assets/js/charts/`):**
  - `chart-adapter.js`: padrão **Adapter** (`ChartLibraryAdapter`) encapsulando criação, atualização e destruição limpa de instâncias `Chart`.
  - `chart-strategies.js`: padrão **Strategy** (`BarChartStrategy`, `LineChartStrategy`, `DonutChartStrategy`) selecionado deterministicamente pelo campo `grafico` retornado do backend (`RN10`–`RN13`), sem permitir troca manual incompatível e tratando percentuais `> 100%` sem truncamento.

## 2. Dashboards, Configuração e Atualização Automática
- **Dashboard Setorial (`dashboard-content.html` + `assets/js/pages/dashboard.js`):**
  - Reutilizável para `BP`, `PAT` e `SEBRAE`; usuários do `PROCON` recebem visão operacional reduzida sem indicadores fictícios.
  - Filtros rápidos (`Mês atual`, `Mês anterior`, `Ano atual`, `Personalizado`), controle de concorrência com `AbortController`, cards informativos (`RF25`), gráficos, tabela auditável (`RF26`), evolução temporal (`RF27`) e exportação PDF (`RF15`).
  - Polling controlado a cada `20s` via `GET /api/v1/indicadores/versao/`, suspenso quando a aba está em segundo plano (`document.hidden`).
- **Catálogo e Configuração (`indicadores.html` + `assets/js/pages/indicadores.js`):**
  - Consulta `GET /api/v1/indicadores/catalogo/` e permite a `Secretário` e `Gestor` (`RF11`/`RF12`) ativar/desativar e reordenar (`↑`/`↓`) no PostgreSQL.
- **Dashboard Estratégico (`indicadores-cruzados.html` + `assets/js/indicadores-cruzados.js`):**
  - Exclusivo para `Secretário` e `Gestor` (`IC-01`–`IC-04` + trilhas `RF34` sem `PROCON`), com exportação PDF estratégica.
