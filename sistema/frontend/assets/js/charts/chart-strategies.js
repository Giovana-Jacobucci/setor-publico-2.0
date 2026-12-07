(function (global) {
  "use strict";

  const PALETTE = [
    "#0f3a63",
    "#0c776b",
    "#f4b233",
    "#2563eb",
    "#64748b",
    "#d97706",
    "#059669",
    "#4f46e5",
  ];

  class BarChartStrategy {
    buildConfig(indicator, seriesData) {
      let labels = [];
      let values = [];
      if (seriesData && Array.isArray(seriesData.serie) && seriesData.serie.length) {
        labels = seriesData.serie.map((s) => s.rotulo);
        values = seriesData.serie.map((s) => Number(s.valor || 0));
      } else if (Array.isArray(indicator.grupos) && indicator.grupos.length) {
        labels = indicator.grupos.map((g) => g.categoria);
        values = indicator.grupos.map((g) => Number(g.valor || 0));
      } else {
        labels = [indicator.codigo];
        values = [Number(indicator.valor || 0)];
      }
      return {
        type: "bar",
        data: {
          labels,
          datasets: [{
            label: `${indicator.nome} (${indicator.unidade || ""})`,
            data: values,
            backgroundColor: labels.map((_, idx) => PALETTE[idx % PALETTE.length]),
            borderRadius: 6,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: { y: { beginAtZero: true } },
        },
      };
    }
  }

  class LineChartStrategy {
    buildConfig(indicator, seriesData) {
      const serie = (seriesData && Array.isArray(seriesData.serie)) ? seriesData.serie : [];
      const labels = serie.length ? serie.map((s) => s.rotulo) : [indicator.periodo.inicio];
      const values = serie.length
        ? serie.map((s) => (s.valor === null || s.valor === undefined ? null : Number(s.valor)))
        : [indicator.valor === null || indicator.valor === undefined ? null : Number(indicator.valor)];
      return {
        type: "line",
        data: {
          labels,
          datasets: [{
            label: `${indicator.nome} (${indicator.unidade || ""})`,
            data: values,
            borderColor: "#0f3a63",
            backgroundColor: "rgba(15, 58, 99, 0.14)",
            tension: 0.25,
            spanGaps: true,
            fill: true,
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          scales: { y: { beginAtZero: true } },
        },
      };
    }
  }

  class DonutChartStrategy {
    buildConfig(indicator) {
      if (Array.isArray(indicator.grupos) && indicator.grupos.length) {
        return {
          type: "doughnut",
          data: {
            labels: indicator.grupos.map((g) => g.categoria),
            datasets: [{
              data: indicator.grupos.map((g) => Number(g.valor || 0)),
              backgroundColor: indicator.grupos.map((_, idx) => PALETTE[idx % PALETTE.length]),
            }],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { position: "bottom" } },
          },
        };
      }

      const pct = Number(indicator.valor || 0);
      if (pct > 100 || pct < 0) {
        return null; // Incompatível com representação proporcional donut (Seção 21)
      }
      const restante = Math.max(0, Number((100 - pct).toFixed(2)));
      return {
        type: "doughnut",
        data: {
          labels: ["Atingido (%)", "Restante (%)"],
          datasets: [{
            data: [pct, restante],
            backgroundColor: ["#0c776b", "#e2e8f0"],
          }],
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { position: "bottom" } },
        },
      };
    }
  }

  const STRATEGIES = {
    bar: new BarChartStrategy(),
    line: new LineChartStrategy(),
    doughnut: new DonutChartStrategy(),
  };

  function renderIndicatorChart(canvasId, indicator, seriesData) {
    const adapter = global.SIGDEI_CHART_ADAPTER;
    if (!adapter) return { rendered: false, reason: "Adaptador de gráfico indisponível." };
    if (["SEM_DADOS", "NAO_CALCULAVEL", "BLOQUEADO"].includes(indicator.status)) {
      adapter.destroy(canvasId);
      return { rendered: false, reason: indicator.motivo_status || "Sem dados suficientes para gráfico." };
    }
    const strategy = STRATEGIES[indicator.grafico];
    if (!strategy) {
      adapter.destroy(canvasId);
      return { rendered: false, reason: `Tipo de gráfico não suportado: ${indicator.grafico}` };
    }
    const cfg = strategy.buildConfig(indicator, seriesData);
    if (!cfg) {
      adapter.destroy(canvasId);
      return {
        rendered: false,
        reason: "Valor percentual superior a 100% — incompatível com proporção donut (RN13).",
      };
    }
    adapter.render(canvasId, cfg);
    return { rendered: true, reason: null };
  }

  global.SIGDEI_CHART_STRATEGIES = {
    BarChartStrategy,
    LineChartStrategy,
    DonutChartStrategy,
    renderIndicatorChart,
  };
})(window);
