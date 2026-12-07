(function (global) {
  "use strict";

  const brlFormatter = new Intl.NumberFormat("pt-BR", {
    style: "currency",
    currency: "BRL",
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  });

  const numFormatter = new Intl.NumberFormat("pt-BR", {
    minimumFractionDigits: 0,
    maximumFractionDigits: 2,
  });

  function formatIndicatorValue(ind) {
    if (!ind || ind.valor === null || ind.valor === undefined) return "—";
    const num = Number(ind.valor);
    if (Number.isNaN(num)) return String(ind.valor);
    if (ind.unidade === "R$") return brlFormatter.format(num);
    if (ind.unidade === "%") return `${numFormatter.format(num)}%`;
    return `${numFormatter.format(num)} ${ind.unidade || ""}`.trim();
  }

  function formatDateBr(iso) {
    if (!iso || typeof iso !== "string") return "";
    const parts = iso.split("-");
    if (parts.length !== 3) return iso;
    return `${parts[2]}/${parts[1]}/${parts[0]}`;
  }

  function statusBadgeLabel(status) {
    const map = {
      OK: "Calculado",
      PROVISORIO: "Provisório",
      SEM_DADOS: "Sem dados",
      NAO_CALCULAVEL: "Não calculável",
      BLOQUEADO: "Bloqueado",
    };
    return map[status] || status || "—";
  }

  global.SIGDEI_FORMATTERS = {
    formatIndicatorValue,
    formatDateBr,
    statusBadgeLabel,
    formatNumber: (v) => numFormatter.format(Number(v || 0)),
    formatCurrency: (v) => brlFormatter.format(Number(v || 0)),
  };
})(window);
