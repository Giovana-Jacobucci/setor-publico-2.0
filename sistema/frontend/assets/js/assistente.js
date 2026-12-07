(function () {
  "use strict";

  const api = window.SIGDEI_API;
  const fmt = window.SIGDEI_FORMATTERS;
  if (!api) return;
  const user = api.requireAuth({ allowedRoles: ["Secretário", "Gestor"] });
  if (!user) return;

  const byId = (id) => document.getElementById(id);

  const state = {
    conversationId: null,
    submitting: false,
    abortCtrl: null,
    selectedModel: "llama3.2:3b",
    cloudProviders: { gemini: false, openai: false, anthropic: false },
  };

  function providerForModel(model) {
    if (model.startsWith("gemini-")) return "gemini";
    if (model.startsWith("gpt-")) return "openai";
    if (model.startsWith("claude-")) return "anthropic";
    return null;
  }

  async function refreshCloudProviders() {
    const container = byId("cloud-status-badges");
    if (!container) return;
    try {
      const data = await api.request("/assistente/provedores/");
      state.cloudProviders = data.provedores || state.cloudProviders;
      container.replaceChildren();
      [
        ["gemini", "Gemini"],
        ["openai", "OpenAI"],
        ["anthropic", "Claude"],
      ].forEach(([key, label]) => {
        const badge = document.createElement("span");
        const ok = Boolean(state.cloudProviders[key]);
        badge.style.padding = "2px 8px";
        badge.style.borderRadius = "999px";
        badge.style.fontWeight = "600";
        badge.style.background = ok ? "#dcfce7" : "#f1f5f9";
        badge.style.color = ok ? "#166534" : "#64748b";
        badge.textContent = ok ? `✓ ${label}` : `${label}: sem chave`;
        container.appendChild(badge);
      });
    } catch (_) {
      // Silencioso
    }
  }

  function openCloudModal(preselectProvider) {
    const modal = byId("cloud-modal");
    if (!modal) return;
    if (preselectProvider) {
      byId("cloud-provider-select").value = preselectProvider;
    }
    byId("cloud-api-key-input").value = "";
    byId("cloud-modal-msg").textContent = "";
    modal.hidden = false;
  }

  function closeCloudModal() {
    const modal = byId("cloud-modal");
    if (modal) modal.hidden = true;
  }

  function todayIso() {
    const d = new Date();
    const m = String(d.getMonth() + 1).padStart(2, "0");
    const day = String(d.getDate()).padStart(2, "0");
    return `${d.getFullYear()}-${m}-${day}`;
  }

  function formatBrDate(iso) {
    if (!iso || !iso.includes("-")) return iso || "";
    const [y, m, d] = iso.split("-");
    return `${d}/${m}/${y}`;
  }

  function getQuickPills(u) {
    const pills = [
      {
        label: "📈 Previsão Próximos Meses",
        question: "Qual a previsão de tendência do BP-I1 para os próximos 3 meses com base nos dados do período?",
        forecast: true,
      },
      {
        label: "📊 Resumo Executivo",
        question: "Me dê um resumo executivo dos indicadores cruzados IC-01 a IC-04 no período selecionado.",
      },
      {
        label: "💰 Crédito & Ticket Médio",
        question: "Quanto foi liberado em crédito pelo Banco do Povo (BP-I1) no período?",
      },
      {
        label: "💼 Vagas & Empregabilidade",
        question: "Quantas vagas foram captadas pelo PAT (PT-I1) no período?",
      },
      {
        label: "🎓 SEBRAE & Formalizações",
        question: "Quantos atendimentos e formalizações de MEI o SEBRAE realizou no período?",
      },
      {
        label: "⚠️ Indeferimentos (BP)",
        question: "Qual a taxa de indeferimento do Banco do Povo (BP-I6) no período?",
      },
      {
        label: "💡 Dicas de Fomento Local",
        question: "Com base nos indicadores do município neste período, quais recomendações práticas você sugere para ampliar o impacto entre SEBRAE, Banco do Povo e PAT?",
      },
    ];
    if (u.nivel_acesso !== "Secretário") {
      const setorCode = u.codigo_setor || u.setor_codigo;
      return pills.filter((p) => {
        if (p.label.includes("Crédito") || p.label.includes("Indeferimentos") || p.label.includes("Previsão")) {
          return setorCode === "BP";
        }
        if (p.label.includes("Vagas")) return setorCode === "PAT";
        if (p.label.includes("SEBRAE")) return setorCode === "SEBRAE";
        return true;
      });
    }
    return pills;
  }

  function appendSystemPill(text) {
    const box = byId("messages-box");
    const pill = document.createElement("div");
    pill.className = "msg-system-pill";
    pill.textContent = text;
    box.appendChild(pill);
    box.scrollTop = box.scrollHeight;
  }

  function appendWelcomeMessage() {
    const start = formatBrDate(byId("ast-start").value);
    const end = formatBrDate(byId("ast-end").value);
    const welcome =
      `Olá! Sou seu Analista de Dados GAFIA com Inteligência Artificial.\n\n` +
      `Estou conectado aos indicadores oficiais do SIGDEI no período de ${start} a ${end}. ` +
      `Como estou rodando de forma 100% local através do Ollama (${state.selectedModel}), você tem análises ilimitadas e gratuitas sem custos de tokens.\n\n` +
      `Pergunte-me qualquer coisa sobre crédito liberado, ticket médio, vagas do PAT, formalizações do SEBRAE, indicadores cruzados (IC-01 a IC-04), previsões de tendência ou recomendações estratégicas!`;
    appendMessage("assistant", welcome);
  }

  function appendMessage(role, text, extra) {
    const box = byId("messages-box");
    const item = document.createElement("article");
    item.className = role === "user" ? "msg-item msg-user" : "msg-item msg-assistant";

    const p = document.createElement("div");
    p.textContent = text;
    item.appendChild(p);

    if (extra && Array.isArray(extra.resultados) && extra.resultados.length) {
      const pills = document.createElement("div");
      pills.className = "msg-results";
      extra.resultados.forEach((r) => {
        const target = r.consolidado || r;
        if (!target.codigo) return;
        const pill = document.createElement("span");
        pill.className = "msg-kpi-pill";
        if (target.status === "PROJECAO" && Array.isArray(target.projecoes)) {
          const pTxt = target.projecoes.map((pr) => `${pr.mes_futuro}: ${pr.valor_projetado}`).join(" | ");
          pill.textContent = `${target.codigo} (${target.tendencia}): ${pTxt}`;
        } else {
          const val = fmt ? fmt.formatIndicatorValue(target) : String(target.valor ?? "—");
          pill.textContent = `${target.codigo}: ${val}`;
        }
        pills.appendChild(pill);
      });
      if (pills.children.length) item.appendChild(pills);
    }

    if (extra && Array.isArray(extra.fontes) && extra.fontes.length) {
      const src = document.createElement("div");
      src.className = "msg-sources";
      src.textContent =
        "Origem dos dados: " +
        extra.fontes
          .map((f) => {
            if (f.tipo === "IA_GERAL") return f.descricao;
            return `${f.indicador} (${(f.setores || []).join(", ") || "Setor"} · ${f.periodo?.inicio || ""} a ${f.periodo?.fim || ""} · View: ${f.view})`;
          })
          .join(" | ");
      item.appendChild(src);
    }

    if (extra && Array.isArray(extra.avisos) && extra.avisos.length) {
      const adv = document.createElement("div");
      adv.className = "msg-sources";
      adv.style.color = "#92400e";
      adv.textContent = `Aviso (${extra.modo_resposta || ""}): ${extra.avisos.join(" ")}`;
      item.appendChild(adv);
    }

    box.appendChild(item);
    box.scrollTop = box.scrollHeight;
  }

  async function refreshStatus() {
    const el = byId("assistant-status");
    try {
      const st = await api.request("/assistente/status/");
      const dot = document.createElement("span");
      dot.className = "status-dot";
      dot.style.background = st.status === "DISPONIVEL" ? "#22c55e" : "#f59e0b";
      el.replaceChildren(dot, document.createTextNode(` Modelo Ativo: ${state.selectedModel} (${st.status})`));
    } catch (_err) {
      el.textContent = "Status: INDISPONÍVEL";
    }
  }

  async function refreshHistory() {
    const list = byId("history-list");
    list.replaceChildren();
    try {
      const data = await api.request("/assistente/historico/");
      const items = data.historico || [];
      if (!items.length) {
        const li = document.createElement("li");
        li.textContent = "Nenhuma consulta registrada ainda.";
        list.appendChild(li);
        return;
      }
      items.slice(0, 8).forEach((h) => {
        const li = document.createElement("li");
        const viewsTxt = (h.views_consultadas || []).join(", ") || "análise geral";
        li.textContent = `${h.pergunta} — [${viewsTxt}] (${h.latencia_ms || 0} ms)`;
        list.appendChild(li);
      });
    } catch (_) {
      // Silencioso
    }
  }

  async function sendQuestion(questionText) {
    if (state.submitting) return;
    const clean = questionText.trim();
    if (!clean) return;

    state.submitting = true;
    state.abortCtrl = new AbortController();
    byId("btn-send-question").disabled = true;
    byId("btn-cancel-wait").hidden = false;
    byId("ask-progress").textContent = `Analisando dados oficiais com ${state.selectedModel}...`;

    appendMessage("user", clean);

    const payload = {
      pergunta: clean,
      conversation_id: state.conversationId,
      modelo_resposta: state.selectedModel,
    };
    const pStart = byId("ast-start").value;
    const pEnd = byId("ast-end").value;
    if (pStart && pEnd) {
      payload.periodo = { inicio: pStart, fim: pEnd };
    }

    try {
      const res = await api.request("/assistente/perguntar/", {
        method: "POST",
        body: JSON.stringify(payload),
        signal: state.abortCtrl.signal,
      });
      state.conversationId = res.conversation_id || state.conversationId;
      appendMessage("assistant", res.resposta, res);
      byId("question-input").value = "";
      byId("ask-progress").textContent = `Concluído (${res.modelo_ativo || state.selectedModel} · ${res.modo_resposta} · ${res.latencia_ms} ms).`;
      await refreshHistory();
    } catch (err) {
      if (err.name === "AbortError") {
        byId("ask-progress").textContent = "Espera no navegador cancelada.";
      } else {
        appendMessage("assistant", err.message || "Não foi possível concluir a consulta.");
        byId("ask-progress").textContent = "";
      }
    } finally {
      state.submitting = false;
      state.abortCtrl = null;
      byId("btn-send-question").disabled = false;
      byId("btn-cancel-wait").hidden = true;
    }
  }

  function init() {
    const startInput = byId("ast-start");
    const endInput = byId("ast-end");
    const today = todayIso();
    startInput.value = `${today.slice(0, 4)}-01-01`;
    endInput.value = today;
    endInput.max = today;

    const modelSelect = byId("model-select");
    modelSelect.addEventListener("change", () => {
      state.selectedModel = modelSelect.value;
      const prov = providerForModel(state.selectedModel);
      appendSystemPill(`⚙ Modelo de IA alternado para: ${state.selectedModel}`);
      refreshStatus();
      if (prov && !state.cloudProviders[prov]) {
        openCloudModal(prov);
      }
    });

    byId("btn-config-cloud").addEventListener("click", () => openCloudModal());
    byId("btn-close-cloud-modal").addEventListener("click", closeCloudModal);
    byId("btn-cancel-cloud-modal").addEventListener("click", closeCloudModal);
    byId("btn-toggle-key").addEventListener("click", () => {
      const inp = byId("cloud-api-key-input");
      inp.type = inp.type === "password" ? "text" : "password";
    });
    byId("cloud-key-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const msg = byId("cloud-modal-msg");
      msg.style.color = "#0f3a63";
      msg.textContent = "Salvando chave...";
      try {
        const res = await api.request("/assistente/provedores/", {
          method: "POST",
          body: JSON.stringify({
            provedor: byId("cloud-provider-select").value,
            api_key: byId("cloud-api-key-input").value,
            salvar_env: byId("cloud-save-env").checked,
          }),
        });
        msg.style.color = "#166534";
        msg.textContent = res.mensagem || "Chave configurada com sucesso!";
        await refreshCloudProviders();
        setTimeout(closeCloudModal, 700);
      } catch (err) {
        msg.style.color = "#b91c1c";
        msg.textContent = err.message || "Erro ao salvar chave.";
      }
    });

    const sugContainer = byId("suggestions-container");
    getQuickPills(user).forEach((item) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = item.forecast ? "quick-pill quick-pill-forecast" : "quick-pill";
      btn.textContent = item.label;
      btn.addEventListener("click", () => sendQuestion(item.question));
      sugContainer.appendChild(btn);
    });

    byId("ask-form").addEventListener("submit", (e) => {
      e.preventDefault();
      sendQuestion(byId("question-input").value);
    });
    byId("btn-cancel-wait").addEventListener("click", () => {
      if (state.abortCtrl) state.abortCtrl.abort();
    });
    byId("btn-new-conv").addEventListener("click", () => {
      state.conversationId = null;
      byId("messages-box").replaceChildren();
      appendWelcomeMessage();
      byId("ask-progress").textContent = "Nova conversa iniciada.";
    });

    appendWelcomeMessage();
    refreshStatus();
    refreshCloudProviders();
    refreshHistory();
  }

  document.addEventListener("DOMContentLoaded", init);
})();
