(function () {
  "use strict";

  const api = window.SIGDEI_API;
  const fmt = window.SIGDEI_FORMATTERS;
  const charts = window.SIGDEI_CHART_STRATEGIES;
  if (!api || !api.requireAuth()) return;

  const byId = (id) => document.getElementById(id);

  const state = {
    user: api.getUser(),
    abortCtrl: null,
    lastVersion: null,
    pollTimer: null,
    lastIndicators: [],
  };

  function isoDate(d) {
    const y = d.getFullYear();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${y}-${m}-${day}`;
  }

  function applyQuickPeriod(kind) {
    const now = new Date();
    let start;
    let end = now;
    if (kind === "mes_atual") {
      start = new Date(now.getFullYear(), now.getMonth(), 1);
    } else if (kind === "mes_anterior") {
      start = new Date(now.getFullYear(), now.getMonth() - 1, 1);
      end = new Date(now.getFullYear(), now.getMonth(), 0);
    } else if (kind === "ano_atual") {
      start = new Date(now.getFullYear(), 0, 1);
    } else {
      return;
    }
    byId("filter_data_inicio").value = isoDate(start);
    byId("filter_data_final").value = isoDate(end);
  }

  function renderProconOperationalView(user) {
    byId("procon-operational-box").hidden = false;
    byId("sector-dashboard-content").hidden = true;
    const sub = byId("welcome-subtitle");
    sub.hidden = false;
    sub.textContent = `Setor ${user.nome_setor || user.setor_nome || "PROCON"} — operação com sigilo de fornecedor reclamado.`;
  }

  function renderCards(indicadores) {
    const grid = byId("kpi-cards-grid");
    grid.replaceChildren();
    indicadores.forEach((ind) => {
      const card = document.createElement("article");
      card.className = "kpi-card";
      const code = document.createElement("span");
      code.className = "badge-code";
      code.textContent = ind.codigo;

      const title = document.createElement("h4");
      title.className = "kpi-title";
      title.textContent = ind.nome;

      const val = document.createElement("div");
      val.className = "kpi-value";
      val.textContent = fmt.formatIndicatorValue(ind);

      const meta = document.createElement("div");
      meta.className = "kpi-meta";
      meta.textContent = `${fmt.statusBadgeLabel(ind.status)}${ind.motivo_status ? " · " + ind.motivo_status : ""}`;

      card.append(code, title, val, meta);
      grid.appendChild(card);
    });
  }

  function renderCharts(indicadores) {
    const grid = byId("charts-grid");
    window.SIGDEI_CHART_ADAPTER.destroyAll();
    grid.replaceChildren();

    indicadores.forEach((ind) => {
      const panel = document.createElement("article");
      panel.className = "chart-card";

      const h4 = document.createElement("h4");
      h4.textContent = `${ind.codigo} — ${ind.nome}`;
      panel.appendChild(h4);

      const canvasWrap = document.createElement("div");
      canvasWrap.className = "chart-canvas-wrap";
      const canvasId = `chart-${ind.codigo}`;
      const canvas = document.createElement("canvas");
      canvas.id = canvasId;
      canvas.setAttribute("aria-label", `Gráfico do indicador ${ind.nome}`);
      canvasWrap.appendChild(canvas);
      panel.appendChild(canvasWrap);

      const note = document.createElement("p");
      note.className = "chart-note";
      panel.appendChild(note);

      grid.appendChild(panel);
      const outcome = charts.renderIndicatorChart(canvasId, ind, null);
      if (!outcome.rendered) {
        canvasWrap.hidden = true;
        note.textContent = outcome.reason;
      } else {
        note.hidden = true;
      }
    });
  }

  function renderTable(indicadores) {
    const tbody = byId("indicators-table-body");
    tbody.replaceChildren();
    if (!indicadores.length) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 6;
      td.textContent = "Nenhum indicador configurado para exibição neste setor.";
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }

    indicadores.forEach((ind) => {
      const tr = document.createElement("tr");
      [
        ind.codigo,
        ind.nome,
        fmt.formatIndicatorValue(ind),
        ind.numerador !== null && ind.numerador !== undefined ? String(ind.numerador) : "—",
        ind.denominador !== null && ind.denominador !== undefined ? String(ind.denominador) : "—",
        fmt.statusBadgeLabel(ind.status),
      ].forEach((txt) => {
        const td = document.createElement("td");
        td.textContent = txt;
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
  }

  async function loadEvolution() {
    const select = byId("evolution-indicator-select");
    const codigo = select.value;
    if (!codigo) return;
    const inicio = byId("filter_data_inicio").value;
    const fim = byId("filter_data_final").value;
    try {
      const data = await api.request(
        `/indicadores/${encodeURIComponent(codigo)}/evolucao/?data_inicio=${inicio}&data_fim=${fim}&granularidade=mensal`
      );
      const ind = state.lastIndicators.find((i) => i.codigo === codigo);
      if (ind) {
        charts.renderIndicatorChart("evolution-chart-canvas", ind, data);
      }
    } catch (err) {
      console.warn("Falha ao carregar evolução:", err);
    }
  }

  async function loadDashboard() {
    const inicio = byId("filter_data_inicio").value;
    const fim = byId("filter_data_final").value;
    if (!inicio || !fim) return;
    if (inicio > fim) {
      byId("dashboard-status").textContent = "A data inicial não pode ser posterior à data final.";
      return;
    }

    if (state.abortCtrl) state.abortCtrl.abort();
    state.abortCtrl = new AbortController();

    const setorSelect = byId("filter_setor");
    const setorParam = (state.user.nivel_acesso === "Secretário" && setorSelect.value)
      ? `&setor=${encodeURIComponent(setorSelect.value)}`
      : "";

    byId("dashboard-status").textContent = "Atualizando indicadores...";
    try {
      const data = await api.request(
        `/indicadores/?data_inicio=${encodeURIComponent(inicio)}&data_fim=${encodeURIComponent(fim)}&apenas_configurados=true${setorParam}`,
        { signal: state.abortCtrl.signal }
      );
      state.lastIndicators = data.indicadores || [];
      renderCards(state.lastIndicators);
      renderCharts(state.lastIndicators);
      renderTable(state.lastIndicators);

      const evoSelect = byId("evolution-indicator-select");
      const prev = evoSelect.value;
      evoSelect.replaceChildren();
      state.lastIndicators.forEach((ind) => {
        evoSelect.appendChild(new Option(`${ind.codigo} — ${ind.nome}`, ind.codigo));
      });
      if (prev && state.lastIndicators.some((i) => i.codigo === prev)) {
        evoSelect.value = prev;
      }
      await loadEvolution();

      const nowStr = new Date().toLocaleTimeString("pt-BR");
      byId("dashboard-status").textContent =
        `Setor: ${data.setor.nome} · Período: ${fmt.formatDateBr(data.periodo.inicio)} a ${fmt.formatDateBr(data.periodo.fim)} · Atualizado às ${nowStr}`;
      if (window.SIGDEI_EVENTS) {
        window.SIGDEI_EVENTS.emit("DashboardDataUpdated", data);
      }
    } catch (err) {
      if (err.name === "AbortError") return;
      byId("dashboard-status").textContent = err.message || "Erro ao atualizar os indicadores.";
    }
  }

  async function exportSectorPdf() {
    const inicio = byId("filter_data_inicio").value;
    const fim = byId("filter_data_final").value;
    const setorSelect = byId("filter_setor");
    const setorParam = (state.user.nivel_acesso === "Secretário" && setorSelect.value)
      ? `&setor=${encodeURIComponent(setorSelect.value)}`
      : "";
    const btn = byId("btn-export-pdf");
    btn.disabled = true;
    btn.textContent = "Gerando PDF...";
    try {
      const res = await api.apiFetch(
        `/relatorios/setorial/pdf/?data_inicio=${encodeURIComponent(inicio)}&data_fim=${encodeURIComponent(fim)}&apenas_configurados=true${setorParam}`
      );
      if (!res.ok) throw new Error("Falha ao gerar relatório PDF.");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      const disp = res.headers.get("Content-Disposition") || "";
      const match = disp.match(/filename="([^"]+)"/);
      a.download = match ? match[1] : `SIGDEI_Relatorio_${inicio}_${fim}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      byId("dashboard-status").textContent = err.message || "Erro na exportação PDF.";
    } finally {
      btn.disabled = false;
      btn.textContent = "Exportar PDF";
    }
  }

  async function pollVersion() {
    if (document.hidden || !api.getAccessToken()) return;
    try {
      const res = await api.request("/indicadores/versao/");
      if (state.lastVersion !== null && res.versao_dados !== state.lastVersion) {
        state.lastVersion = res.versao_dados;
        await loadDashboard();
      } else {
        state.lastVersion = res.versao_dados;
      }
    } catch (_) {
      // Silencioso no polling de fundo; mantém último estado visível
    }
  }

  async function init() {
    const freshUser = await api.request("/usuarios/me/").catch(() => state.user);
    state.user = freshUser;
    byId("welcome-msg").textContent = `Bem-vindo, ${freshUser.nome}!`;

    const userSectorCode = freshUser.codigo_setor || freshUser.setor_codigo;
    if (userSectorCode === "PROCON" && freshUser.nivel_acesso !== "Secretário") {
      renderProconOperationalView(freshUser);
      return;
    }

    byId("sector-dashboard-content").hidden = false;
    byId("procon-operational-box").hidden = true;
    applyQuickPeriod("mes_atual");

    if (freshUser.nivel_acesso === "Secretário") {
      byId("sector-filter-wrap").hidden = false;
      const setores = await api.request("/setores/");
      const sel = byId("filter_setor");
      sel.replaceChildren();
      setores.filter((s) => s.possui_indicadores_proprios).forEach((s) => {
        sel.appendChild(new Option(`${s.nome} (${s.codigo})`, s.codigo));
      });
      sel.addEventListener("change", loadDashboard);
    }

    byId("quick-period-select").addEventListener("change", (e) => {
      applyQuickPeriod(e.target.value);
      if (e.target.value !== "personalizado") loadDashboard();
    });
    byId("form-filtro").addEventListener("submit", (e) => {
      e.preventDefault();
      loadDashboard();
    });
    byId("evolution-indicator-select").addEventListener("change", loadEvolution);
    byId("btn-export-pdf").addEventListener("click", exportSectorPdf);

    await loadDashboard();
    state.pollTimer = window.setInterval(pollVersion, 20000);
    window.addEventListener("beforeunload", () => {
      if (state.pollTimer) window.clearInterval(state.pollTimer);
    });
  }

  document.addEventListener("DOMContentLoaded", init);
})();
