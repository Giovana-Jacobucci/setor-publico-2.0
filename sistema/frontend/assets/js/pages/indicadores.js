(function () {
  "use strict";

  const api = window.SIGDEI_API;
  if (!api || !api.requireAuth()) return;

  const byId = (id) => document.getElementById(id);
  const state = {
    user: api.getUser(),
    configs: [],
    selectedSector: null,
  };

  function showMsg(msg, isError) {
    const box = byId("cfg-feedback");
    if (!msg) {
      box.hidden = true;
      box.textContent = "";
      return;
    }
    box.hidden = false;
    box.textContent = msg;
    box.className = isError ? "alert alert-error" : "alert alert-success";
  }

  function renderCatalog(itens) {
    const container = byId("indicadores-container");
    container.replaceChildren();
    if (!itens.length) {
      const p = document.createElement("p");
      p.textContent = "Nenhum indicador autorizado no catálogo.";
      container.appendChild(p);
      return;
    }

    itens.forEach((ind) => {
      const card = document.createElement("article");
      card.className = "card-indicador";

      const badge = document.createElement("span");
      badge.className = "badge-code";
      badge.textContent = ind.codigo;

      const title = document.createElement("h3");
      title.className = "card-title";
      title.textContent = ind.nome;

      const formula = document.createElement("p");
      formula.className = "card-meta";
      formula.textContent = `Como é calculado: ${ind.formula_descricao}`;

      card.append(badge, title, formula);
      container.appendChild(card);
    });
  }

  function renderConfigTable() {
    const tbody = byId("cfg-table-body");
    tbody.replaceChildren();
    state.configs.forEach((item, idx) => {
      const tr = document.createElement("tr");

      const tdCheck = document.createElement("td");
      const cb = document.createElement("input");
      cb.type = "checkbox";
      cb.checked = Boolean(item.exibir);
      cb.setAttribute("aria-label", `Exibir indicador ${item.codigo}`);
      cb.addEventListener("change", () => {
        item.exibir = cb.checked;
      });
      tdCheck.appendChild(cb);

      const tdCode = document.createElement("td");
      tdCode.textContent = item.codigo;

      const tdName = document.createElement("td");
      tdName.textContent = item.nome;

      const tdOrder = document.createElement("td");
      tdOrder.textContent = String(idx + 1);

      const tdActions = document.createElement("td");
      const btnUp = document.createElement("button");
      btnUp.type = "button";
      btnUp.className = "btn btn-sm";
      btnUp.textContent = "↑";
      btnUp.disabled = idx === 0;
      btnUp.setAttribute("aria-label", `Mover ${item.codigo} para cima`);
      btnUp.addEventListener("click", () => {
        const tmp = state.configs[idx - 1];
        state.configs[idx - 1] = state.configs[idx];
        state.configs[idx] = tmp;
        renderConfigTable();
      });

      const btnDown = document.createElement("button");
      btnDown.type = "button";
      btnDown.className = "btn btn-sm";
      btnDown.textContent = "↓";
      btnDown.disabled = idx === state.configs.length - 1;
      btnDown.setAttribute("aria-label", `Mover ${item.codigo} para baixo`);
      btnDown.addEventListener("click", () => {
        const tmp = state.configs[idx + 1];
        state.configs[idx + 1] = state.configs[idx];
        state.configs[idx] = tmp;
        renderConfigTable();
      });

      tdActions.append(btnUp, document.createTextNode(" "), btnDown);
      tr.append(tdCheck, tdCode, tdName, tdOrder, tdActions);
      tbody.appendChild(tr);
    });
  }

  async function loadConfigForSector(sectorCode) {
    const q = sectorCode ? `?setor=${encodeURIComponent(sectorCode)}` : "";
    const data = await api.request(`/indicadores/configuracao/${q}`);
    state.configs = (data.configuracoes || []).map((c) => ({ ...c }));
    renderConfigTable();
  }

  async function saveConfig() {
    showMsg("", false);
    const btn = byId("btn-save-cfg");
    btn.disabled = true;
    try {
      const q = state.selectedSector ? `?setor=${encodeURIComponent(state.selectedSector)}` : "";
      const payload = {
        indicadores: state.configs.map((item, idx) => ({
          codigo: item.codigo,
          exibir: Boolean(item.exibir),
          ordem: idx + 1,
        })),
      };
      const updated = await api.request(`/indicadores/configuracao/${q}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      });
      state.configs = (updated.configuracoes || []).map((c) => ({ ...c }));
      renderConfigTable();
      showMsg("Configuração de indicadores salva com sucesso.", false);
    } catch (err) {
      showMsg(err.message || "Falha ao salvar configuração.", true);
    } finally {
      btn.disabled = false;
    }
  }

  async function init() {
    const freshUser = await api.request("/usuarios/me/").catch(() => state.user);
    state.user = freshUser;

    try {
      const cat = await api.request("/indicadores/catalogo/");
      let itens = Array.isArray(cat) ? cat : (cat.results || []);
      const userSector = freshUser.codigo_setor || freshUser.setor_codigo;
      if (freshUser.nivel_acesso !== "Secretário" && userSector) {
        itens = itens.filter((ind) => ind.codigo_setor === userSector);
      }
      renderCatalog(itens);
    } catch (err) {
      showMsg(err.message || "Erro ao carregar catálogo.", true);
    }

    const userSectorCode = freshUser.codigo_setor || freshUser.setor_codigo;
    const canConfigure = ["Secretário", "Gestor"].includes(freshUser.nivel_acesso) &&
      (freshUser.nivel_acesso === "Secretário" || userSectorCode !== "PROCON");
    if (canConfigure) {
      byId("config-panel").hidden = false;
      if (freshUser.nivel_acesso === "Secretário") {
        byId("cfg-sector-wrap").hidden = false;
        const setores = await api.request("/setores/");
        const sel = byId("cfg-sector-select");
        sel.replaceChildren();
        setores.filter((s) => s.possui_indicadores_proprios).forEach((s) => {
          sel.appendChild(new Option(`${s.nome} (${s.codigo})`, s.codigo));
        });
        state.selectedSector = sel.value;
        sel.addEventListener("change", async () => {
          state.selectedSector = sel.value;
          await loadConfigForSector(state.selectedSector);
        });
      }
      await loadConfigForSector(state.selectedSector);
      byId("btn-save-cfg").addEventListener("click", saveConfig);
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
