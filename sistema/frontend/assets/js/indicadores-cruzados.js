(function () {
  "use strict";

  const api = window.SIGDEI_API;
  const fmt = window.SIGDEI_FORMATTERS;
  const charts = window.SIGDEI_CHART_STRATEGIES;
  if (!api || !api.requireAuth()) return;

  const byId = (id) => document.getElementById(id);
  const user = api.getUser();

  let abortCtrl = null;

  function isoDate(d) {
    return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  }

  function denyAccess() {
    byId("cross-denied").hidden = false;
    byId("cross-cards").hidden = true;
    byId("cross-export").hidden = true;
    document.querySelectorAll(".cross-filters, .cross-grid, .cross-table-panel").forEach((el) => {
      el.hidden = true;
    });
  }

  function renderCards(indicadores) {
    const grid = byId("cross-cards");
    grid.replaceChildren();
    indicadores.forEach((ind) => {
      const card = document.createElement("article");
      card.className = "cross-card";
      const code = document.createElement("span");
      code.className = "cross-kicker";
      code.textContent = ind.codigo;

      const title = document.createElement("h3");
      title.textContent = ind.nome;

      const value = document.createElement("strong");
      value.textContent = fmt.formatIndicatorValue(ind);

      card.append(code, title, value);
      grid.appendChild(card);
    });
  }

  function renderCharts(indicadores) {
    const container = byId("cross-charts");
    window.SIGDEI_CHART_ADAPTER.destroyAll();
    container.replaceChildren();

    indicadores.forEach((ind) => {
      const box = document.createElement("div");
      box.style.marginBottom = "18px";
      const h4 = document.createElement("h4");
      h4.textContent = ind.nome;
      h4.style.margin = "0 0 8px";

      const wrap = document.createElement("div");
      wrap.style.position = "relative";
      wrap.style.height = "210px";
      const canvas = document.createElement("canvas");
      const cid = `cross-chart-${ind.codigo}`;
      canvas.id = cid;
      wrap.appendChild(canvas);

      const note = document.createElement("p");
      note.style.fontSize = "0.85rem";
      note.style.color = "#475467";

      box.append(h4, wrap, note);
      container.appendChild(box);

      const res = charts.renderIndicatorChart(cid, ind, null);
      if (!res.rendered) {
        wrap.hidden = true;
        note.textContent = res.reason;
      } else {
        note.hidden = true;
      }
    });
  }

  function renderTable(indicadores) {
    const tbody = byId("cross-table-body");
    tbody.replaceChildren();
    indicadores.forEach((ind) => {
      const tr = document.createElement("tr");
      const numDen = `${ind.numerador ?? "—"} / ${ind.denominador ?? "—"}`;
      [
        ind.codigo,
        ind.nome,
        fmt.formatIndicatorValue(ind),
        numDen,
        `${fmt.statusBadgeLabel(ind.status)} (${ind.fonte})`,
      ].forEach((val) => {
        const td = document.createElement("td");
        td.textContent = String(val);
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
  }

  function renderTrails(trailsData) {
    const tbody = byId("cross-trails-body");
    tbody.replaceChildren();
    const trilhas = trailsData.trilhas || [];
    if (!trilhas.length) {
      const tr = document.createElement("tr");
      const td = document.createElement("td");
      td.colSpan = 3;
      td.textContent = "Nenhuma empresa multissetorial registrada no período.";
      tr.appendChild(td);
      tbody.appendChild(tr);
      return;
    }

    trilhas.forEach((t) => {
      const tr = document.createElement("tr");
      const tdEmp = document.createElement("td");
      tdEmp.textContent = t.razao_social;

      const tdSetores = document.createElement("td");
      tdSetores.textContent = (t.setores || []).join(" → ");

      const tdEventos = document.createElement("td");
      tdEventos.textContent = (t.eventos || [])
        .map((e) => `${fmt.formatDateBr(e.data_atendimento)} [${e.setor_codigo}: ${e.tipo_atendimento} - ${e.desfecho}]`)
        .join(" | ");

      tr.append(tdEmp, tdSetores, tdEventos);
      tbody.appendChild(tr);
    });
  }

  async function loadCrossData() {
    const inicio = byId("cross-start").value;
    const fim = byId("cross-end").value;
    if (!inicio || !fim) return;
    if (inicio > fim) {
      byId("cross-status").textContent = "A data inicial não pode ser posterior à final.";
      return;
    }

    if (abortCtrl) abortCtrl.abort();
    abortCtrl = new AbortController();
    byId("cross-status").textContent = "Carregando indicadores...";

    try {
      const [crossData, trailsData] = await Promise.all([
        api.request(`/indicadores-cruzados/?data_inicio=${inicio}&data_fim=${fim}`, { signal: abortCtrl.signal }),
        api.request(`/indicadores-cruzados/IC-04/detalhamento/?data_inicio=${inicio}&data_fim=${fim}`, { signal: abortCtrl.signal }),
      ]);
      const indicadores = crossData.indicadores || [];
      renderCards(indicadores);
      renderCharts(indicadores);
      renderTable(indicadores);
      renderTrails(trailsData);
      byId("cross-period-label").textContent = `${fmt.formatDateBr(inicio)} a ${fmt.formatDateBr(fim)}`;
      byId("cross-status").textContent = `Atualizado às ${new Date().toLocaleTimeString("pt-BR")}`;
    } catch (err) {
      if (err.name === "AbortError") return;
      if (err.status === 403) {
        denyAccess();
        return;
      }
      byId("cross-status").textContent = err.message || "Falha ao consultar indicadores cruzados.";
    }
  }

  async function exportCrossPdf() {
    const inicio = byId("cross-start").value;
    const fim = byId("cross-end").value;
    const btn = byId("cross-export");
    btn.disabled = true;
    btn.textContent = "Gerando PDF...";
    try {
      const res = await api.apiFetch(`/relatorios/impacto-cruzado/pdf/?data_inicio=${inicio}&data_fim=${fim}`);
      if (!res.ok) throw new Error("Não foi possível gerar o PDF estratégico.");
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      const disp = res.headers.get("Content-Disposition") || "";
      const match = disp.match(/filename="([^"]+)"/);
      a.download = match ? match[1] : `SIGDEI_Impacto_Cruzado_${inicio}_${fim}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      byId("cross-status").textContent = err.message || "Erro ao exportar PDF.";
    } finally {
      btn.disabled = false;
      btn.textContent = "Exportar PDF";
    }
  }

  function init() {
    if (!["Secretário", "Gestor"].includes(user.nivel_acesso)) {
      denyAccess();
      return;
    }
    const now = new Date();
    byId("cross-start").value = isoDate(new Date(now.getFullYear(), 0, 1));
    byId("cross-end").value = isoDate(now);
    byId("cross-apply").addEventListener("click", loadCrossData);
    byId("cross-export").addEventListener("click", exportCrossPdf);
    loadCrossData();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
