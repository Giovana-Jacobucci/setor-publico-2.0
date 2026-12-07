(function () {
  "use strict";

  const api = window.SIGDEI_API;
  if (!api || !api.requireAuth()) return;

  const byId = (id) => document.getElementById(id);

  const state = {
    config: null,
    lookup: null,
    currentCnpj: "",
    values: {},
    submitting: false,
    idempotencyKey: null,
  };

  function generateUuid() {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      return window.crypto.randomUUID();
    }
    return "idem-" + Date.now() + "-" + Math.random().toString(16).slice(2);
  }

  function normalizeCnpj(value) {
    return String(value || "").replace(/[.\-/\s]/g, "").toUpperCase();
  }

  function applyAlphanumericCnpjMask(raw) {
    const clean = String(raw || "").replace(/[^A-Za-z0-9]/g, "").toUpperCase().slice(0, 14);
    let out = "";
    for (let i = 0; i < clean.length; i += 1) {
      if (i === 2 || i === 5) out += ".";
      else if (i === 8) out += "/";
      else if (i === 12) out += "-";
      out += clean[i];
    }
    return out;
  }

  function todayIso() {
    const now = new Date();
    const y = now.getFullYear();
    const m = String(now.getMonth() + 1).padStart(2, "0");
    const d = String(now.getDate()).padStart(2, "0");
    return `${y}-${m}-${d}`;
  }

  function showGlobalFeedback(message, isError) {
    const box = byId("global-feedback");
    if (!message) {
      box.hidden = true;
      box.textContent = "";
      box.className = "alert";
      return;
    }
    box.hidden = false;
    box.textContent = message;
    box.className = isError ? "alert alert-error" : "alert alert-success";
    box.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }

  function clearFieldErrors() {
    document.querySelectorAll(".field-error").forEach((el) => {
      el.textContent = "";
    });
  }

  function setFieldError(code, messages) {
    const target = byId(`${code}-error`);
    if (target) {
      target.textContent = Array.isArray(messages) ? messages.join(" ") : String(messages);
    }
  }

  function evaluateCondition(spec) {
    if (!spec) return false;
    if (spec.all) return spec.all.every(evaluateCondition);
    if (spec.any) return spec.any.some(evaluateCondition);

    const field = spec.field;
    const actual = field === "desfecho"
      ? byId("desfecho-select").value
      : (field === "data_atendimento" ? byId("data-atendimento-input").value : state.values[field]);

    if (spec.op === "is_present") {
      const present = actual !== undefined && actual !== null && actual !== "";
      return present === Boolean(spec.value);
    }
    if (spec.op === "eq") return actual === spec.value;
    if (spec.op === "neq") return actual !== spec.value;
    if (spec.op === "in") return Array.isArray(spec.value) && spec.value.includes(actual);
    if (spec.op === "not_in") return Array.isArray(spec.value) && !spec.value.includes(actual);
    return false;
  }

  function formatMoneyInput(value) {
    const digits = String(value || "").replace(/\D/g, "");
    if (!digits) return "";
    const cents = (Number(digits) / 100).toFixed(2);
    const parts = cents.split(".");
    parts[0] = parts[0].replace(/\B(?=(\d{3})+(?!\d))/g, ".");
    return `${parts[0]},${parts[1]}`;
  }

  function renderDynamicFields() {
    const grid = byId("dynamic-fields-grid");
    grid.replaceChildren();
    if (!state.config) return;

    const campos = (state.config.campos_especificos || []).filter(
      (c) => !["PT08", "PT09", "PT12"].includes(c.codigo)
    );
    const cbos = state.config.ocupacoes_cbo || [];

    campos.forEach((campo) => {
      if (campo.automatico) {
        const autoWrap = document.createElement("div");
        autoWrap.className = "form-group";
        const label = document.createElement("label");
        label.className = "form-label";
        label.textContent = campo.nome;
        const info = document.createElement("input");
        info.className = "form-control";
        info.type = "text";
        info.disabled = true;
        info.value = "Calculado automaticamente no registro";
        autoWrap.append(label, info);
        grid.appendChild(autoWrap);
        return;
      }

      const isRequired = Boolean(campo.obrigatorio) || evaluateCondition(campo.condicao_obrigatoria);
      const wrap = document.createElement("div");
      wrap.className = "form-group";
      wrap.dataset.fieldCode = campo.codigo;

      const label = document.createElement("label");
      label.className = "form-label";
      label.htmlFor = `dyn-${campo.codigo}`;
      label.textContent = campo.nome;
      if (isRequired) {
        const mark = document.createElement("span");
        mark.className = "req-mark";
        mark.textContent = "*";
        label.appendChild(mark);
      }

      let control;
      const currentVal = state.values[campo.codigo];

      if (campo.tipo_dado === "enumeracao") {
        control = document.createElement("select");
        control.className = "form-control";
        const emptyOpt = document.createElement("option");
        emptyOpt.value = "";
        emptyOpt.textContent = "Selecione...";
        control.appendChild(emptyOpt);
        (campo.dominio_valores || []).forEach((optVal) => {
          const opt = document.createElement("option");
          opt.value = optVal;
          opt.textContent = optVal;
          if (currentVal === optVal) opt.selected = true;
          control.appendChild(opt);
        });
      } else if (campo.tipo_dado === "booleano") {
        control = document.createElement("select");
        control.className = "form-control";
        [
          ["", "Selecione..."],
          ["true", "Sim"],
          ["false", "Não"],
        ].forEach(([val, txt]) => {
          const opt = document.createElement("option");
          opt.value = val;
          opt.textContent = txt;
          if (currentVal !== undefined && currentVal !== "" && String(currentVal) === val) {
            opt.selected = true;
          }
          control.appendChild(opt);
        });
      } else if (campo.tipo_dado === "referencia_dominio") {
        control = document.createElement("select");
        control.className = "form-control";
        const emptyOpt = document.createElement("option");
        emptyOpt.value = "";
        emptyOpt.textContent = "Selecione a ocupação CBO...";
        control.appendChild(emptyOpt);
        cbos.forEach((cbo) => {
          const opt = document.createElement("option");
          opt.value = String(cbo.id_ocupacao);
          opt.textContent = `${cbo.codigo} — ${cbo.titulo}`;
          if (String(currentVal || "") === String(cbo.id_ocupacao)) opt.selected = true;
          control.appendChild(opt);
        });
      } else {
        control = document.createElement("input");
        control.className = "form-control";
        if (campo.tipo_dado === "data") {
          control.type = "date";
          control.max = todayIso();
        } else if (campo.tipo_dado === "inteiro") {
          control.type = "number";
          control.step = "1";
          control.min = "0";
        } else if (campo.tipo_dado === "monetario") {
          control.type = "text";
          control.inputMode = "decimal";
          control.placeholder = "0,00";
        } else if (campo.tipo_dado === "decimal") {
          control.type = "number";
          control.step = "0.01";
        } else {
          control.type = "text";
        }
        if (currentVal !== undefined && currentVal !== null) {
          control.value = String(currentVal);
        }
      }

      control.id = `dyn-${campo.codigo}`;
      control.required = isRequired;

      const errEl = document.createElement("div");
      errEl.id = `${campo.codigo}-error`;
      errEl.className = "field-error";

      control.addEventListener("input", () => {
        if (campo.tipo_dado === "monetario") {
          control.value = formatMoneyInput(control.value);
        }
        state.values[campo.codigo] = control.value;
      });

      control.addEventListener("change", () => {
        if (campo.tipo_dado === "booleano") {
          state.values[campo.codigo] = control.value === "" ? "" : control.value === "true";
        } else {
          state.values[campo.codigo] = control.value;
        }
        // Reavalia apenas os indicadores de obrigatoriedade condicional preservando valores já digitados
        updateConditionalRequiredMarkers();
      });

      wrap.append(label, control, errEl);
      grid.appendChild(wrap);
    });
  }

  function updateConditionalRequiredMarkers() {
    if (!state.config) return;
    (state.config.campos_especificos || []).forEach((campo) => {
      if (campo.automatico) return;
      const wrap = document.querySelector(`[data-field-code="${campo.codigo}"]`);
      const control = byId(`dyn-${campo.codigo}`);
      if (!wrap || !control) return;
      const label = wrap.querySelector("label");
      const requiredNow = Boolean(campo.obrigatorio) || evaluateCondition(campo.condicao_obrigatoria);
      control.required = requiredNow;
      const existingMark = label.querySelector(".req-mark");
      if (requiredNow && !existingMark) {
        const mark = document.createElement("span");
        mark.className = "req-mark";
        mark.textContent = "*";
        label.appendChild(mark);
      } else if (!requiredNow && existingMark) {
        existingMark.remove();
      }
    });
  }

  function renderHistory(lookupData) {
    const container = byId("history-container");
    const list = byId("history-timeline");
    const emptyMsg = byId("history-empty");
    list.replaceChildren();

    if (!lookupData || !lookupData.encontrada) {
      container.hidden = true;
      return;
    }

    container.hidden = false;
    const items = lookupData.historico_resumido || [];
    if (!items.length) {
      emptyMsg.hidden = false;
      return;
    }
    emptyMsg.hidden = true;
    items.forEach((item) => {
      const li = document.createElement("li");
      li.className = "timeline-item";
      const left = document.createElement("div");
      const title = document.createElement("strong");
      title.textContent = `${item.setor_nome} — ${item.tipo_atendimento}`;
      const meta = document.createElement("div");
      meta.className = "timeline-meta";
      meta.textContent = `Data: ${item.data_atendimento} · Desfecho: ${item.desfecho}`;
      left.append(title, meta);
      li.appendChild(left);
      list.appendChild(li);
    });
  }

  async function loadConfiguration(sectorCode) {
    const query = sectorCode ? `?setor=${encodeURIComponent(sectorCode)}` : "";
    const cfg = await api.request(`/atendimentos/configuracao/${query}`);
    state.config = cfg;
    state.values = {};
    state.idempotencyKey = generateUuid();

    byId("actor-badge").textContent = `${cfg.usuario.nome} · ${cfg.setor.nome} (${cfg.setor.codigo})`;

    const proconBox = byId("procon-notice");
    if (cfg.aviso_procon) {
      proconBox.hidden = false;
      proconBox.textContent = cfg.aviso_procon;
    } else {
      proconBox.hidden = true;
      proconBox.textContent = "";
    }

    const sectorWrap = byId("sector-selector-wrap");
    const sectorSelect = byId("sector-select");
    if (cfg.pode_selecionar_setor) {
      sectorWrap.hidden = false;
      sectorSelect.replaceChildren();
      (cfg.setores_disponiveis || []).forEach((s) => {
        const opt = document.createElement("option");
        opt.value = s.codigo;
        opt.textContent = `${s.nome} (${s.codigo})`;
        if (s.codigo === cfg.setor.codigo) opt.selected = true;
        sectorSelect.appendChild(opt);
      });

      const consultSectorWrap = byId("consult-sector-wrap");
      const consultSectorSelect = byId("consult-sector-select");
      if (consultSectorWrap && consultSectorSelect) {
        consultSectorWrap.hidden = false;
        const prevConsult = consultSectorSelect.value;
        consultSectorSelect.replaceChildren(new Option("Todos os setores", ""));
        (cfg.setores_disponiveis || []).forEach((s) => {
          consultSectorSelect.appendChild(new Option(`${s.nome} (${s.codigo})`, s.codigo));
        });
        if (prevConsult) consultSectorSelect.value = prevConsult;
      }
    } else {
      sectorWrap.hidden = true;
      const consultSectorWrap = byId("consult-sector-wrap");
      if (consultSectorWrap) consultSectorWrap.hidden = true;
    }

    const ramoSelect = byId("ramo-atividade-select");
    ramoSelect.replaceChildren(new Option("Selecione...", ""));
    (cfg.nucleo_comum.ramos_atividade || []).forEach((ramo) => {
      ramoSelect.appendChild(new Option(ramo, ramo));
    });

    const desfechoSelect = byId("desfecho-select");
    desfechoSelect.replaceChildren(new Option("Selecione...", ""));
    (cfg.nucleo_comum.desfechos || []).forEach((desf) => {
      desfechoSelect.appendChild(new Option(desf, desf));
    });

    renderDynamicFields();
  }

  async function lookupCnpj(options = {}) {
    const preserveFeedback = Boolean(options && options.preserveFeedback);
    clearFieldErrors();
    if (!preserveFeedback) {
      showGlobalFeedback("", false);
    }
    const raw = byId("cnpj-input").value;
    const norm = normalizeCnpj(raw);
    if (norm.length !== 14) {
      setFieldError("cnpj", "Informe um CNPJ completo de 14 caracteres.");
      return;
    }

    try {
      const data = await api.request(`/empresas/consultar/?cnpj=${encodeURIComponent(norm)}`);
      state.lookup = data;
      state.currentCnpj = data.cnpj;

      const summary = byId("company-summary");
      const warning = byId("previous-warning");
      const newFields = byId("new-company-fields");

      if (data.encontrada && data.empresa) {
        summary.hidden = false;
        summary.textContent = `Empresa localizada: ${data.empresa.razao_social} · CNPJ ${data.empresa.cnpj_formatado} · Ramo: ${data.empresa.ramo_atividade}`;
        newFields.hidden = true;
        byId("razao-social-input").value = "";
        byId("ramo-atividade-select").value = "";
      } else {
        summary.hidden = false;
        summary.textContent = `CNPJ ${data.cnpj_formatado} válido e ainda não cadastrado. Preencha Razão Social e Ramo de Atividade abaixo.`;
        newFields.hidden = false;
      }

      if (data.aviso_outros_setores) {
        warning.hidden = false;
        warning.textContent = data.aviso_outros_setores;
      } else {
        warning.hidden = true;
        warning.textContent = "";
      }

      renderHistory(data);
    } catch (err) {
      const msg = (err.data && err.data.cnpj) ? err.data.cnpj : (err.message || "Falha ao consultar CNPJ.");
      setFieldError("cnpj", msg);
    }
  }

  function buildCamposEspecificosPayload() {
    const payload = {};
    (state.config.campos_especificos || []).forEach((campo) => {
      if (campo.automatico) return;
      const val = state.values[campo.codigo];
      if (val !== undefined && val !== null && val !== "") {
        payload[campo.codigo] = val;
      }
    });
    return payload;
  }

  async function submitAttendance(event) {
    event.preventDefault();
    if (state.submitting) return;
    clearFieldErrors();
    showGlobalFeedback("", false);

    if (!state.config) {
      showGlobalFeedback("Configuração do setor ainda não foi carregada. Recarregue a página e tente novamente.", true);
      return;
    }

    if (!state.lookup) {
      const norm = normalizeCnpj(byId("cnpj-input").value);
      const msg = norm.length !== 14
        ? "Informe um CNPJ completo de 14 caracteres e clique em Consultar CNPJ antes de registrar."
        : "Clique em 'Consultar CNPJ' antes de registrar o atendimento.";
      setFieldError("cnpj", msg);
      showGlobalFeedback(msg, true);
      byId(norm.length !== 14 ? "cnpj-input" : "btn-lookup-cnpj").focus();
      return;
    }

    const payload = {
      data_atendimento: byId("data-atendimento-input").value,
      desfecho: byId("desfecho-select").value,
      empresa: {
        cnpj: state.currentCnpj,
      },
      campos_especificos: buildCamposEspecificosPayload(),
    };

    if (state.config.pode_selecionar_setor) {
      payload.setor_codigo = byId("sector-select").value;
    }

    if (!state.lookup.encontrada) {
      payload.empresa.razao_social = byId("razao-social-input").value.trim();
      payload.empresa.ramo_atividade = byId("ramo-atividade-select").value;
    }

    const btn = byId("btn-submit-attendance");
    state.submitting = true;
    btn.disabled = true;
    btn.textContent = "Registrando...";

    try {
      const result = await api.request("/atendimentos/", {
        method: "POST",
        headers: { "Idempotency-Key": state.idempotencyKey || generateUuid() },
        body: JSON.stringify(payload),
      });
      showGlobalFeedback(
        `Atendimento #${result.atendimento.id} registrado com sucesso no setor ${result.atendimento.setor.nome}.`,
        false
      );
      state.values = {};
      state.idempotencyKey = generateUuid();
      byId("desfecho-select").value = "";
      renderDynamicFields();
      await lookupCnpj({ preserveFeedback: true });
    } catch (err) {
      const data = err.data || {};
      if (data.campos && typeof data.campos === "object") {
        Object.entries(data.campos).forEach(([k, v]) => setFieldError(k, v));
      }
      if (data.empresa && typeof data.empresa === "object") {
        Object.entries(data.empresa).forEach(([k, v]) => setFieldError(k, v));
      }
      ["cnpj", "data_atendimento", "desfecho", "razao_social", "ramo_atividade"].forEach((k) => {
        if (data[k]) setFieldError(k, data[k]);
      });
      showGlobalFeedback(err.message || "Corrija os campos destacados e tente novamente.", true);
    } finally {
      state.submitting = false;
      btn.disabled = false;
      btn.textContent = "Registrar Atendimento";
    }
  }

  function showConsultFeedback(message, isError) {
    const box = byId("consult-feedback");
    if (!box) return;
    if (!message) {
      box.hidden = true;
      box.textContent = "";
      box.className = "alert";
      return;
    }
    box.hidden = false;
    box.textContent = message;
    box.className = isError ? "alert alert-error" : "alert alert-success";
  }

  function formatIsoDateBr(iso) {
    if (!iso || typeof iso !== "string") return "—";
    const parts = iso.split("-");
    return parts.length === 3 ? `${parts[2]}/${parts[1]}/${parts[0]}` : iso;
  }

  function renderAttendanceList(items) {
    const list = byId("attendances-list");
    const statusEl = byId("consult-status");
    list.replaceChildren();

    if (!items.length) {
      statusEl.textContent = "Nenhum atendimento encontrado com os filtros informados.";
      return;
    }

    statusEl.textContent = `${items.length} atendimento(s) exibido(s).`;
    const desfechos = (state.config && state.config.nucleo_comum && state.config.nucleo_comum.desfechos) || [
      "Resolvido",
      "Orientado a procurar outro setor",
      "Pendente",
      "Não elegível",
    ];

    items.forEach((item) => {
      const card = document.createElement("article");
      card.className = "consult-item";

      const head = document.createElement("div");
      head.className = "consult-item-head";

      const title = document.createElement("div");
      title.className = "consult-item-title";
      title.textContent = `#${item.id} · ${item.empresa.razao_social} (${item.empresa.cnpj_formatado})`;

      const badge = document.createElement("span");
      badge.className = "atend-badge";
      badge.textContent = `${item.setor.nome} (${item.setor.codigo})`;

      head.append(title, badge);

      const meta = document.createElement("div");
      meta.className = "consult-item-meta";
      const extras = [];
      extras.push(`Data: ${formatIsoDateBr(item.data_atendimento)}`);
      if (item.colaborador && item.colaborador.nome) {
        extras.push(`Atendente: ${item.colaborador.nome}`);
      }
      const campos = item.campos_especificos || {};
      const tipo = campos.PT01 || campos.BP01 || campos.SB01 || campos.PC01;
      if (tipo) extras.push(`Tipo/Etapa: ${tipo}`);
      if (item.setor.codigo === "PAT" && campos.PT02 !== undefined) {
        extras.push(`Vagas captadas: ${campos.PT02}`);
      }
      meta.textContent = extras.join(" · ");

      const actions = document.createElement("div");
      actions.className = "consult-item-actions";

      const desfGroup = document.createElement("div");
      desfGroup.className = "form-group";
      const desfLabel = document.createElement("label");
      desfLabel.className = "form-label";
      desfLabel.htmlFor = `upd-desfecho-${item.id}`;
      desfLabel.textContent = "Desfecho";
      const desfSelect = document.createElement("select");
      desfSelect.id = `upd-desfecho-${item.id}`;
      desfSelect.className = "form-control";
      desfechos.forEach((d) => {
        const opt = new Option(d, d);
        if (d === item.desfecho) opt.selected = true;
        desfSelect.appendChild(opt);
      });
      desfGroup.append(desfLabel, desfSelect);
      actions.appendChild(desfGroup);

      let vagasInput = null;
      if (item.setor.codigo === "PAT") {
        const vagasGroup = document.createElement("div");
        vagasGroup.className = "form-group";
        const vagasLabel = document.createElement("label");
        vagasLabel.className = "form-label";
        vagasLabel.htmlFor = `upd-vagas-${item.id}`;
        vagasLabel.textContent = "Vagas preenchidas";
        vagasInput = document.createElement("input");
        vagasInput.id = `upd-vagas-${item.id}`;
        vagasInput.className = "form-control";
        vagasInput.type = "number";
        vagasInput.min = "0";
        vagasInput.step = "1";
        vagasInput.placeholder = "0";
        const currentVagas = item.vagas_preenchidas !== null && item.vagas_preenchidas !== undefined
          ? item.vagas_preenchidas
          : campos.PT12;
        if (currentVagas !== null && currentVagas !== undefined) {
          vagasInput.value = String(currentVagas);
        }
        vagasGroup.append(vagasLabel, vagasInput);
        actions.appendChild(vagasGroup);
      }

      const saveBtn = document.createElement("button");
      saveBtn.type = "button";
      saveBtn.className = "btn btn-primary";
      saveBtn.style.height = "42px";
      saveBtn.style.width = "auto";
      saveBtn.textContent = "Salvar";

      const inlineMsg = document.createElement("span");
      inlineMsg.className = "consult-inline-msg";

      saveBtn.addEventListener("click", async () => {
        inlineMsg.textContent = "";
        inlineMsg.className = "consult-inline-msg";
        const payload = { desfecho: desfSelect.value };
        if (vagasInput) {
          payload.vagas_preenchidas = vagasInput.value === "" ? null : Number(vagasInput.value);
        }
        saveBtn.disabled = true;
        saveBtn.textContent = "Salvando...";
        try {
          await api.request(`/atendimentos/${item.id}/`, {
            method: "PATCH",
            body: JSON.stringify(payload),
          });
          inlineMsg.textContent = "Atualizado com sucesso.";
          inlineMsg.className = "consult-inline-msg is-ok";
        } catch (err) {
          inlineMsg.textContent = err.message || "Falha ao atualizar.";
          inlineMsg.className = "consult-inline-msg is-err";
        } finally {
          saveBtn.disabled = false;
          saveBtn.textContent = "Salvar";
        }
      });

      actions.append(saveBtn, inlineMsg);
      card.append(head, meta, actions);
      list.appendChild(card);
    });
  }

  async function loadAttendancesList() {
    showConsultFeedback("", false);
    const statusEl = byId("consult-status");
    statusEl.textContent = "Consultando atendimentos...";

    const params = new URLSearchParams();
    const sectorSelect = byId("consult-sector-select");
    if (state.config && state.config.pode_selecionar_setor && sectorSelect && sectorSelect.value) {
      params.set("setor", sectorSelect.value);
    }
    const cnpjRaw = normalizeCnpj(byId("consult-cnpj-input").value);
    if (cnpjRaw) params.set("cnpj", cnpjRaw);
    const startVal = byId("consult-start-input").value;
    if (startVal) params.set("data_inicio", startVal);
    const endVal = byId("consult-end-input").value;
    if (endVal) params.set("data_fim", endVal);

    const qs = params.toString() ? `?${params.toString()}` : "";
    try {
      const data = await api.request(`/atendimentos/${qs}`);
      const items = Array.isArray(data) ? data : (data.results || []);
      renderAttendanceList(items);
    } catch (err) {
      statusEl.textContent = "";
      showConsultFeedback(err.message || "Erro ao consultar atendimentos do setor.", true);
    }
  }

  function switchTab(tabName) {
    const isReg = tabName === "registrar";
    const btnReg = byId("tab-btn-registrar");
    const btnCon = byId("tab-btn-consultar");
    const panelReg = byId("tab-panel-registrar");
    const panelCon = byId("tab-panel-consultar");

    btnReg.classList.toggle("is-active", isReg);
    btnReg.setAttribute("aria-selected", String(isReg));
    btnCon.classList.toggle("is-active", !isReg);
    btnCon.setAttribute("aria-selected", String(!isReg));

    panelReg.hidden = !isReg;
    panelCon.hidden = isReg;
    if (!isReg) {
      loadAttendancesList();
    }
  }

  async function init() {
    const today = todayIso();
    const dateInput = byId("data-atendimento-input");
    dateInput.value = today;
    dateInput.max = today;

    byId("tab-btn-registrar").addEventListener("click", () => switchTab("registrar"));
    byId("tab-btn-consultar").addEventListener("click", () => switchTab("consultar"));
    byId("consult-cnpj-input").addEventListener("input", (e) => {
      e.target.value = applyAlphanumericCnpjMask(e.target.value);
    });
    byId("consult-filter-form").addEventListener("submit", (e) => {
      e.preventDefault();
      loadAttendancesList();
    });

    byId("cnpj-input").addEventListener("input", (e) => {
      e.target.value = applyAlphanumericCnpjMask(e.target.value);
      state.lookup = null;
      state.currentCnpj = "";
      byId("company-summary").hidden = true;
      byId("previous-warning").hidden = true;
      byId("new-company-fields").hidden = true;
      byId("history-container").hidden = true;
    });

    byId("btn-lookup-cnpj").addEventListener("click", () => lookupCnpj());
    byId("desfecho-select").addEventListener("change", updateConditionalRequiredMarkers);
    byId("sector-select").addEventListener("change", async (e) => {
      await loadConfiguration(e.target.value);
      if (state.currentCnpj) await lookupCnpj();
    });
    byId("attendance-form").addEventListener("submit", submitAttendance);
    byId("btn-reset-form").addEventListener("click", () => {
      state.values = {};
      state.idempotencyKey = generateUuid();
      byId("desfecho-select").value = "";
      byId("data-atendimento-input").value = todayIso();
      clearFieldErrors();
      showGlobalFeedback("", false);
      renderDynamicFields();
    });

    try {
      await loadConfiguration(null);
    } catch (err) {
      showGlobalFeedback(err.message || "Erro ao carregar configuração de atendimentos.", true);
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
