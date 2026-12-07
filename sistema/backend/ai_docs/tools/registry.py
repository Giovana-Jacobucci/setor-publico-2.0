"""Registro fechado de ferramentas (ToolRegistry) consumindo exclusivamente IndicatorFacade."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from rest_framework.exceptions import ValidationError

from sector.domain.indicator_contracts import EscopoIndicador
from sector.indicators import IndicatorFacade
from sector.models import Indicador
from users.models import NivelAcesso, Users


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    description: str
    required_params: tuple[str, ...]
    optional_params: tuple[str, ...]
    handler: Callable[..., dict[str, Any]]


class ToolRegistry:
    """Lista fechada e auditável de ferramentas do Assistente GAFIA (RNF11)."""

    def __init__(self, *, indicator_facade: IndicatorFacade | None = None) -> None:
        self.facade = indicator_facade or IndicatorFacade()
        self._tools: dict[str, ToolDefinition] = {
            "consultar_indicador": ToolDefinition(
                name="consultar_indicador",
                description="Consulta um indicador oficial específico (setorial autorizado ou cruzado IC-01..IC-04).",
                required_params=("codigo_indicador", "data_inicio", "data_fim"),
                optional_params=("setor", "periodo_relativo"),
                handler=self._consultar_indicador,
            ),
            "consultar_indicadores_setoriais": ToolDefinition(
                name="consultar_indicadores_setoriais",
                description="Consulta indicadores oficiais de um setor autorizado no período.",
                required_params=("data_inicio", "data_fim"),
                optional_params=("setor", "codigos_indicadores", "periodo_relativo"),
                handler=self._consultar_indicadores_setoriais,
            ),
            "consultar_indicadores_cruzados": ToolDefinition(
                name="consultar_indicadores_cruzados",
                description="Consulta os indicadores cruzados de fomento (IC-01 a IC-04).",
                required_params=("data_inicio", "data_fim"),
                optional_params=("indicadores", "periodo_relativo"),
                handler=self._consultar_indicadores_cruzados,
            ),
            "comparar_periodos": ToolDefinition(
                name="comparar_periodos",
                description="Compara um indicador oficial entre Período A e Período B.",
                required_params=("codigo_indicador", "inicio_a", "fim_a", "inicio_b", "fim_b"),
                optional_params=("setor",),
                handler=self._comparar_periodos,
            ),
            "consultar_evolucao": ToolDefinition(
                name="consultar_evolucao",
                description="Consulta a evolução mensal ou anual de um indicador oficial.",
                required_params=("codigo_indicador", "data_inicio", "data_fim"),
                optional_params=("granularidade",),
                handler=self._consultar_evolucao,
            ),
            "consultar_definicao_indicador": ToolDefinition(
                name="consultar_definicao_indicador",
                description="Explica fórmula, unidade, gráfico e view oficial de um indicador do catálogo.",
                required_params=("codigo_indicador",),
                optional_params=(),
                handler=self._consultar_definicao_indicador,
            ),
            "consultar_resumo_autorizado": ToolDefinition(
                name="consultar_resumo_autorizado",
                description="Recupera um resumo limitado dos indicadores cruzados ou do setor autorizado.",
                required_params=("data_inicio", "data_fim"),
                optional_params=("setor", "abrangencia"),
                handler=self._consultar_resumo_autorizado,
            ),
            "projetar_tendencia_indicador": ToolDefinition(
                name="projetar_tendencia_indicador",
                description="Calcula projeção estatística (regressão linear simples) sobre a série histórica mensal oficial de um indicador autorizado.",
                required_params=("codigo_indicador", "data_inicio", "data_fim"),
                optional_params=("horizonte_meses",),
                handler=self._projetar_tendencia_indicador,
            ),
        }

    def list_tool_names(self) -> list[str]:
        return list(self._tools.keys())

    def get(self, name: str) -> ToolDefinition | None:
        return self._tools.get(name)

    def execute(self, *, name: str, user: Users, params: dict[str, Any]) -> dict[str, Any]:
        tool = self._tools.get(name)
        if tool is None:
            raise ValidationError({"ferramenta": f"Ferramenta não autorizada ou inexistente: {name}."})
        allowed = set(tool.required_params) | set(tool.optional_params)
        unknown = set(params.keys()) - allowed
        if unknown:
            raise ValidationError({"parametros": f"Parâmetros desconhecidos: {sorted(unknown)}."})
        for req in tool.required_params:
            if req not in params or params[req] in (None, ""):
                raise ValidationError({"parametros": f"Parâmetro obrigatório ausente: {req}."})
        return tool.handler(user=user, params=params)

    def _consultar_indicador(self, *, user: Users, params: dict[str, Any]) -> dict[str, Any]:
        res = self.facade.get_indicator(
            user=user,
            codigo=str(params["codigo_indicador"]),
            data_inicio=str(params["data_inicio"]),
            data_fim=str(params["data_fim"]),
        )
        return {"resultados": [res], "views": [res["fonte"]]}

    def _consultar_indicadores_setoriais(self, *, user: Users, params: dict[str, Any]) -> dict[str, Any]:
        data = self.facade.get_sector_indicators(
            user=user,
            setor_codigo=params.get("setor"),
            data_inicio=str(params["data_inicio"]),
            data_fim=str(params["data_fim"]),
            apenas_configurados=False,
        )
        indicadores = data.get("indicadores", [])
        codigos = params.get("codigos_indicadores")
        if isinstance(codigos, list) and codigos:
            wanted = {str(c).strip().upper() for c in codigos}
            indicadores = [i for i in indicadores if i["codigo"] in wanted]
        indicadores = indicadores[:9]
        views = sorted({i["fonte"] for i in indicadores if i.get("fonte")})
        return {"resultados": indicadores, "views": views}

    def _consultar_indicadores_cruzados(self, *, user: Users, params: dict[str, Any]) -> dict[str, Any]:
        data = self.facade.get_cross_indicators(
            user=user,
            data_inicio=str(params["data_inicio"]),
            data_fim=str(params["data_fim"]),
        )
        indicadores = data.get("indicadores", [])
        wanted = params.get("indicadores")
        if isinstance(wanted, list) and wanted:
            allowed_cross = {"IC-01", "IC-02", "IC-03", "IC-04"}
            filtro = {str(c).strip().upper() for c in wanted} & allowed_cross
            if not filtro:
                raise ValidationError({"indicadores": "Informe códigos válidos entre IC-01 e IC-04."})
            indicadores = [i for i in indicadores if i["codigo"] in filtro]
        views = sorted({i["fonte"] for i in indicadores if i.get("fonte")})
        return {"resultados": indicadores, "views": views}

    def _comparar_periodos(self, *, user: Users, params: dict[str, Any]) -> dict[str, Any]:
        cmp_res = self.facade.compare_periods(
            user=user,
            codigo=str(params["codigo_indicador"]),
            inicio_a=str(params["inicio_a"]),
            fim_a=str(params["fim_a"]),
            inicio_b=str(params["inicio_b"]),
            fim_b=str(params["fim_b"]),
        )
        return {"resultados": [cmp_res], "views": [cmp_res["fonte"]]}

    def _consultar_evolucao(self, *, user: Users, params: dict[str, Any]) -> dict[str, Any]:
        evo = self.facade.get_evolution(
            user=user,
            codigo=str(params["codigo_indicador"]),
            data_inicio=str(params["data_inicio"]),
            data_fim=str(params["data_fim"]),
            granularidade=str(params.get("granularidade") or "mensal"),
        )
        fonte = evo["consolidado"]["fonte"]
        return {"resultados": [evo], "views": [fonte]}

    def _consultar_definicao_indicador(self, *, user: Users, params: dict[str, Any]) -> dict[str, Any]:
        code = str(params["codigo_indicador"]).strip().upper()
        autorizados = {i.codigo: i for i in self.facade.get_authorized_catalog(user=user)}
        ind = autorizados.get(code)
        if ind is None:
            raise ValidationError({"codigo_indicador": f"Indicador '{code}' inexistente ou não autorizado."})
        return {
            "resultados": [
                {
                    "codigo": ind.codigo,
                    "nome": ind.nome,
                    "escopo": ind.escopo,
                    "setor": ind.id_setor.codigo if ind.id_setor_id else "CRUZADO",
                    "tipo_dado": ind.tipo_dado,
                    "unidade": ind.unidade,
                    "grafico": ind.tipo_grafico,
                    "formula_descricao": ind.formula_descricao,
                    "fonte": ind.view_origem,
                    "status": "DEFINICAO",
                }
            ],
            "views": [ind.view_origem],
        }

    def _consultar_resumo_autorizado(self, *, user: Users, params: dict[str, Any]) -> dict[str, Any]:
        if user.nivel_acesso == NivelAcesso.SECRETARIO and not params.get("setor"):
            return self._consultar_indicadores_cruzados(user=user, params=params)

    def _projetar_tendencia_indicador(self, *, user: Users, params: dict[str, Any]) -> dict[str, Any]:
        """Calcula projeção estatística determinística (regressão linear simples) sobre série oficial."""
        horizonte = max(1, min(6, int(params.get("horizonte_meses") or 3)))
        evo = self.facade.get_evolution(
            user=user,
            codigo=str(params["codigo_indicador"]),
            data_inicio=str(params["data_inicio"]),
            data_fim=str(params["data_fim"]),
            granularidade="mensal",
        )
        consolidado = evo["consolidado"]
        serie = evo.get("serie", [])
        pontos_numericos: list[tuple[int, float, str]] = []
        for idx, ponto in enumerate(serie):
            raw_val = ponto.get("valor") if "valor" in ponto else (ponto.get("resultado") or {}).get("valor")
            label = str(ponto.get("rotulo") or ponto.get("periodo") or ponto.get("inicio") or "")
            if raw_val is not None and not isinstance(raw_val, bool):
                try:
                    pontos_numericos.append((idx, float(raw_val), label))
                except (TypeError, ValueError):
                    continue

        fonte = consolidado.get("fonte")
        if len(pontos_numericos) < 2:
            return {
                "resultados": [
                    {
                        "codigo": consolidado.get("codigo"),
                        "nome": consolidado.get("nome"),
                        "unidade": consolidado.get("unidade"),
                        "fonte": fonte,
                        "periodo": consolidado.get("periodo"),
                        "status": "SEM_DADOS",
                        "motivo_status": "São necessários ao menos 2 meses com valores numéricos na série oficial para calcular projeção estatística.",
                        "historico_utilizado": [{"periodo": p[2], "valor": p[1]} for p in pontos_numericos],
                        "projecoes": [],
                    }
                ],
                "views": [fonte] if fonte else [],
            }

        n = len(pontos_numericos)
        xs = [p[0] for p in pontos_numericos]
        ys = [p[1] for p in pontos_numericos]
        mean_x = sum(xs) / n
        mean_y = sum(ys) / n
        denom = sum((x - mean_x) ** 2 for x in xs)
        slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / denom if denom else 0.0
        intercept = mean_y - slope * mean_x

        if slope > 0.01:
            tendencia = "ALTA"
        elif slope < -0.01:
            tendencia = "QUEDA"
        else:
            tendencia = "ESTAVEL"

        last_x = xs[-1]
        projecoes = []
        for step in range(1, horizonte + 1):
            pred = max(0.0, round(intercept + slope * (last_x + step), 2))
            projecoes.append({"mes_futuro": f"+{step} mês(es)", "valor_projetado": pred})

        return {
            "resultados": [
                {
                    "codigo": consolidado.get("codigo"),
                    "nome": consolidado.get("nome"),
                    "unidade": consolidado.get("unidade"),
                    "fonte": fonte,
                    "periodo": consolidado.get("periodo"),
                    "status": "PROJECAO",
                    "tendencia": tendencia,
                    "inclinacao_mensal": round(slope, 4),
                    "historico_utilizado": [{"periodo": p[2], "valor": p[1]} for p in pontos_numericos],
                    "projecoes": projecoes,
                    "metodologia": "Regressão linear simples sobre série mensal oficial",
                    "aviso_metodologico": "Projeção estatística baseada em tendência histórica; não constitui garantia de resultado futuro.",
                }
            ],
            "views": [fonte] if fonte else [],
        }
        if user.id_setor_id and user.id_setor.possui_indicadores_proprios and params.get("abrangencia") != "CRUZADO":
            res = self._consultar_indicadores_setoriais(user=user, params=params)
            res["resultados"] = res["resultados"][:4]
            return res
        return self._consultar_indicadores_cruzados(user=user, params=params)

    def _projetar_tendencia_indicador(self, *, user: Users, params: dict[str, Any]) -> dict[str, Any]:
        """Calcula projeção estatística determinística (regressão linear simples) sobre série oficial."""
        horizonte = max(1, min(6, int(params.get("horizonte_meses") or 3)))
        evo = self.facade.get_evolution(
            user=user,
            codigo=str(params["codigo_indicador"]),
            data_inicio=str(params["data_inicio"]),
            data_fim=str(params["data_fim"]),
            granularidade="mensal",
        )
        consolidado = evo["consolidado"]
        serie = evo.get("serie", [])
        pontos_numericos: list[tuple[int, float, str]] = []
        for idx, ponto in enumerate(serie):
            raw_val = ponto.get("valor") if "valor" in ponto else (ponto.get("resultado") or {}).get("valor")
            label = str(ponto.get("rotulo") or ponto.get("periodo") or ponto.get("inicio") or "")
            if raw_val is not None and not isinstance(raw_val, bool):
                try:
                    pontos_numericos.append((idx, float(raw_val), label))
                except (TypeError, ValueError):
                    continue

        fonte = consolidado.get("fonte")
        if len(pontos_numericos) < 2:
            return {
                "resultados": [
                    {
                        "codigo": consolidado.get("codigo"),
                        "nome": consolidado.get("nome"),
                        "unidade": consolidado.get("unidade"),
                        "fonte": fonte,
                        "periodo": consolidado.get("periodo"),
                        "status": "SEM_DADOS",
                        "motivo_status": "São necessários ao menos 2 meses com valores numéricos na série oficial para calcular projeção estatística.",
                        "historico_utilizado": [{"periodo": p[2], "valor": p[1]} for p in pontos_numericos],
                        "projecoes": [],
                    }
                ],
                "views": [fonte] if fonte else [],
            }

        n = len(pontos_numericos)
        xs = [p[0] for p in pontos_numericos]
        ys = [p[1] for p in pontos_numericos]
        mean_x = sum(xs) / n
        mean_y = sum(ys) / n
        denom = sum((x - mean_x) ** 2 for x in xs)
        slope = sum((x - mean_x) * (y - mean_y) for x, y in zip(xs, ys)) / denom if denom else 0.0
        intercept = mean_y - slope * mean_x

        if slope > 0.01:
            tendencia = "ALTA"
        elif slope < -0.01:
            tendencia = "QUEDA"
        else:
            tendencia = "ESTAVEL"

        last_x = xs[-1]
        projecoes = []
        for step in range(1, horizonte + 1):
            pred = max(0.0, round(intercept + slope * (last_x + step), 2))
            projecoes.append({"mes_futuro": f"+{step} mês(es)", "valor_projetado": pred})

        return {
            "resultados": [
                {
                    "codigo": consolidado.get("codigo"),
                    "nome": consolidado.get("nome"),
                    "unidade": consolidado.get("unidade"),
                    "fonte": fonte,
                    "periodo": consolidado.get("periodo"),
                    "status": "PROJECAO",
                    "tendencia": tendencia,
                    "inclinacao_mensal": round(slope, 4),
                    "historico_utilizado": [{"periodo": p[2], "valor": p[1]} for p in pontos_numericos],
                    "projecoes": projecoes,
                    "metodologia": "Regressão linear simples sobre série mensal oficial",
                    "aviso_metodologico": "Projeção estatística baseada em tendência histórica; não constitui garantia de resultado futuro.",
                }
            ],
            "views": [fonte] if fonte else [],
        }
