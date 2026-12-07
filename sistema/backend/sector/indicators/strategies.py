"""Estratégias determinísticas (GoF Strategy) e registro fechado de indicadores oficiais."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from .contracts import (
    IndicatorContext,
    IndicatorQueryPort,
    IndicatorResult,
    IndicatorStatus,
    IndicatorStrategy,
    make_result,
)


_TWO_DECIMALS = Decimal("0.01")
_HUNDRED = Decimal("100")
_HUNDRED_THOUSAND = Decimal("100000")


def _d(val: Any) -> Decimal:
    if val is None:
        return Decimal("0")
    if isinstance(val, Decimal):
        return val
    return Decimal(str(val))


def _q2(val: Decimal) -> Decimal:
    return val.quantize(_TWO_DECIMALS, rounding=ROUND_HALF_UP)


# =============================================================================
# BANCO DO POVO (BP-I1 a BP-I9)
# =============================================================================

class BPI1VolumeCreditoStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            """
            SELECT COALESCE(SUM(valor_aprovado), 0) AS total_valor, COUNT(*) AS qtd
            FROM vw_ind_bp_base
            WHERE etapa = 'Liberada' AND data_liberacao BETWEEN %s AND %s
            """,
            [context.data_inicio, context.data_fim],
        )
        qtd = int(row.get("qtd") or 0)
        if qtd == 0:
            return make_result(
                context,
                setores=["BP"],
                data_referencia="BP08 (data_liberacao)",
                status=IndicatorStatus.SEM_DADOS,
                valor=Decimal("0.00"),
                numerador=0,
                motivo_status="Nenhuma operação de crédito liberada no período.",
            )
        return make_result(
            context,
            setores=["BP"],
            data_referencia="BP08 (data_liberacao)",
            status=IndicatorStatus.OK,
            valor=_q2(_d(row["total_valor"])),
            auxiliar={"operacoes_liberadas": qtd},
        )


class BPI2TicketMedioStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            """
            SELECT COALESCE(SUM(valor_aprovado), 0) AS total_valor, COUNT(*) AS qtd
            FROM vw_ind_bp_base
            WHERE etapa = 'Liberada' AND data_liberacao BETWEEN %s AND %s
            """,
            [context.data_inicio, context.data_fim],
        )
        qtd = int(row.get("qtd") or 0)
        total = _d(row.get("total_valor"))
        if qtd == 0:
            return make_result(
                context,
                setores=["BP"],
                data_referencia="BP08 (data_liberacao)",
                status=IndicatorStatus.NAO_CALCULAVEL,
                numerador=Decimal("0.00"),
                denominador=0,
                motivo_status="Nenhuma operação liberada (denominador zero).",
            )
        return make_result(
            context,
            setores=["BP"],
            data_referencia="BP08 (data_liberacao)",
            status=IndicatorStatus.OK,
            valor=_q2(total / Decimal(qtd)),
            numerador=_q2(total),
            denominador=qtd,
        )


class BPI3TaxaConversaoStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            """
            SELECT
                (SELECT COUNT(*) FROM vw_ind_bp_base
                 WHERE etapa = 'Liberada' AND data_liberacao BETWEEN %s AND %s) AS liberadas,
                (SELECT COUNT(*) FROM vw_ind_bp_base
                 WHERE etapa IN ('Proposta protocolada', 'Em análise', 'Aprovada', 'Indeferida', 'Liberada', 'Desistência')
                   AND data_protocolo BETWEEN %s AND %s) AS protocoladas
            """,
            [context.data_inicio, context.data_fim, context.data_inicio, context.data_fim],
        )
        num = int(row.get("liberadas") or 0)
        den = int(row.get("protocoladas") or 0)
        limitacao = (
            "Provisório (PEND-07): sem identificador único de proposta entre etapas; "
            "cálculo por contagem de registros liberados sobre propostas protocoladas no período."
        )
        if den == 0:
            return make_result(
                context,
                setores=["BP"],
                data_referencia="BP08 (numerador) / BP06 (denominador)",
                status=IndicatorStatus.NAO_CALCULAVEL,
                numerador=num,
                denominador=0,
                motivo_status="Nenhuma proposta protocolada no período (denominador zero).",
                limitacao=limitacao,
            )
        pct = _q2((Decimal(num) / Decimal(den)) * _HUNDRED)
        return make_result(
            context,
            setores=["BP"],
            data_referencia="BP08 (numerador) / BP06 (denominador)",
            status=IndicatorStatus.PROVISORIO,
            valor=pct,
            numerador=num,
            denominador=den,
            limitacao=limitacao,
        )


class BPI4TempoAnaliseStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            """
            SELECT AVG((data_decisao - data_protocolo)::numeric) AS media_dias, COUNT(*) AS qtd
            FROM vw_ind_bp_base
            WHERE data_decisao IS NOT NULL
              AND data_protocolo IS NOT NULL
              AND data_decisao BETWEEN %s AND %s
            """,
            [context.data_inicio, context.data_fim],
        )
        qtd = int(row.get("qtd") or 0)
        if qtd == 0:
            return make_result(
                context,
                setores=["BP"],
                data_referencia="BP07 (data_decisao)",
                status=IndicatorStatus.SEM_DADOS,
                denominador=0,
                motivo_status="Nenhum registro com data de protocolo e decisão no período.",
            )
        return make_result(
            context,
            setores=["BP"],
            data_referencia="BP07 (data_decisao)",
            status=IndicatorStatus.OK,
            valor=_q2(_d(row["media_dias"])),
            denominador=qtd,
        )


class BPI5TempoLiberacaoStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            """
            SELECT AVG((data_liberacao - data_protocolo)::numeric) AS media_dias, COUNT(*) AS qtd
            FROM vw_ind_bp_base
            WHERE etapa = 'Liberada'
              AND data_liberacao IS NOT NULL
              AND data_protocolo IS NOT NULL
              AND data_liberacao BETWEEN %s AND %s
            """,
            [context.data_inicio, context.data_fim],
        )
        qtd = int(row.get("qtd") or 0)
        if qtd == 0:
            return make_result(
                context,
                setores=["BP"],
                data_referencia="BP08 (data_liberacao)",
                status=IndicatorStatus.SEM_DADOS,
                denominador=0,
                motivo_status="Nenhuma operação liberada com data de protocolo e liberação no período.",
            )
        return make_result(
            context,
            setores=["BP"],
            data_referencia="BP08 (data_liberacao)",
            status=IndicatorStatus.OK,
            valor=_q2(_d(row["media_dias"])),
            denominador=qtd,
        )


class BPI6IndeferimentoMotivoStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        rows = query_port.fetch_grouped_metrics(
            """
            SELECT motivo_indeferimento AS categoria, COUNT(*) AS qtd
            FROM vw_ind_bp_base
            WHERE etapa = 'Indeferida'
              AND motivo_indeferimento IS NOT NULL
              AND data_decisao BETWEEN %s AND %s
            GROUP BY motivo_indeferimento
            ORDER BY qtd DESC, motivo_indeferimento ASC
            """,
            [context.data_inicio, context.data_fim],
        )
        total = sum(int(r["qtd"]) for r in rows)
        if total == 0:
            return make_result(
                context,
                setores=["BP"],
                data_referencia="BP07 (data_decisao)",
                status=IndicatorStatus.SEM_DADOS,
                denominador=0,
                motivo_status="Nenhuma proposta indeferida no período.",
            )
        grupos = [
            {
                "categoria": r["categoria"],
                "quantidade": int(r["qtd"]),
                "denominador": total,
                "valor": f"{_q2((Decimal(int(r['qtd'])) / Decimal(total)) * _HUNDRED):.2f}",
            }
            for r in rows
        ]
        return make_result(
            context,
            setores=["BP"],
            data_referencia="BP07 (data_decisao)",
            status=IndicatorStatus.OK,
            denominador=total,
            grupos=grupos,
        )


class BPI7DistribuicaoFinalidadeStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        rows = query_port.fetch_grouped_metrics(
            """
            SELECT finalidade AS categoria, COUNT(*) AS qtd
            FROM vw_ind_bp_base
            WHERE finalidade IS NOT NULL
              AND data_atendimento BETWEEN %s AND %s
            GROUP BY finalidade
            ORDER BY qtd DESC, finalidade ASC
            """,
            [context.data_inicio, context.data_fim],
        )
        total = sum(int(r["qtd"]) for r in rows)
        if total == 0:
            return make_result(
                context,
                setores=["BP"],
                data_referencia="C01 (data_atendimento)",
                status=IndicatorStatus.SEM_DADOS,
                denominador=0,
                motivo_status="Nenhum atendimento do Banco do Povo no período.",
            )
        grupos = [
            {
                "categoria": r["categoria"],
                "quantidade": int(r["qtd"]),
                "denominador": total,
                "valor": f"{_q2((Decimal(int(r['qtd'])) / Decimal(total)) * _HUNDRED):.2f}",
            }
            for r in rows
        ]
        return make_result(
            context,
            setores=["BP"],
            data_referencia="C01 (data_atendimento)",
            status=IndicatorStatus.OK,
            denominador=total,
            grupos=grupos,
        )


class BPI8OcupacoesPor100kStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            """
            SELECT
                COALESCE(SUM(pessoas_ocupadas), 0) AS soma_ocupacoes,
                COALESCE(SUM(valor_aprovado), 0) AS soma_credito,
                COUNT(*) AS qtd
            FROM vw_ind_bp_base
            WHERE etapa = 'Liberada' AND data_liberacao BETWEEN %s AND %s
            """,
            [context.data_inicio, context.data_fim],
        )
        credito = _d(row.get("soma_credito"))
        ocupacoes = int(row.get("soma_ocupacoes") or 0)
        if credito <= 0:
            return make_result(
                context,
                setores=["BP"],
                data_referencia="BP08 (data_liberacao)",
                status=IndicatorStatus.NAO_CALCULAVEL,
                numerador=ocupacoes,
                denominador=Decimal("0.00"),
                motivo_status="Crédito liberado igual a zero no período (denominador zero).",
            )
        ratio = _q2(Decimal(ocupacoes) / (credito / _HUNDRED_THOUSAND))
        return make_result(
            context,
            setores=["BP"],
            data_referencia="BP08 (data_liberacao)",
            status=IndicatorStatus.OK,
            valor=ratio,
            numerador=ocupacoes,
            denominador=_q2(credito),
            limitacao="Representa ocupações declaradas nas operações liberadas; não implica causalidade direta.",
        )


class BPI9CreditoPorRamoStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        rows = query_port.fetch_grouped_metrics(
            """
            SELECT ramo_atividade AS categoria, COALESCE(SUM(valor_aprovado), 0) AS valor, COUNT(*) AS qtd
            FROM vw_ind_bp_base
            WHERE etapa = 'Liberada' AND data_liberacao BETWEEN %s AND %s
            GROUP BY ramo_atividade
            ORDER BY valor DESC, ramo_atividade ASC
            """,
            [context.data_inicio, context.data_fim],
        )
        if not rows:
            return make_result(
                context,
                setores=["BP"],
                data_referencia="BP08 (data_liberacao)",
                status=IndicatorStatus.SEM_DADOS,
                motivo_status="Nenhuma operação liberada no período.",
            )
        grupos = [
            {
                "categoria": r["categoria"],
                "valor": f"{_q2(_d(r['valor'])):.2f}",
                "quantidade": int(r["qtd"]),
            }
            for r in rows
        ]
        total = sum((_d(r["valor"]) for r in rows), Decimal("0"))
        return make_result(
            context,
            setores=["BP"],
            data_referencia="BP08 (data_liberacao)",
            status=IndicatorStatus.OK,
            valor=_q2(total),
            grupos=grupos,
        )


# =============================================================================
# PAT (PT-I1 a PT-I9)
# =============================================================================

class PTI1VagasCaptadasStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            """
            SELECT COALESCE(SUM(vagas_captadas), 0) AS total_vagas, COUNT(*) AS registros
            FROM vw_ind_pat_base
            WHERE tipo_atendimento = 'Captação de vaga' AND data_abertura BETWEEN %s AND %s
            """,
            [context.data_inicio, context.data_fim],
        )
        regs = int(row.get("registros") or 0)
        if regs == 0:
            return make_result(
                context,
                setores=["PAT"],
                data_referencia="PT10 (data_abertura)",
                status=IndicatorStatus.SEM_DADOS,
                valor=0,
                motivo_status="Nenhuma captação de vaga registrada no período.",
            )
        return make_result(
            context,
            setores=["PAT"],
            data_referencia="PT10 (data_abertura)",
            status=IndicatorStatus.OK,
            valor=int(row.get("total_vagas") or 0),
            auxiliar={"registros_captacao": regs},
        )


class PTI2VagasPreenchidasStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            """
            SELECT COUNT(*) AS contratados
            FROM vw_ind_pat_base
            WHERE resultado_encaminhamento = 'Contratado' AND data_atendimento BETWEEN %s AND %s
            """,
            [context.data_inicio, context.data_fim],
        )
        qtd = int(row.get("contratados") or 0)
        return make_result(
            context,
            setores=["PAT"],
            data_referencia="C01 (data_atendimento)",
            status=IndicatorStatus.OK if qtd > 0 else IndicatorStatus.SEM_DADOS,
            valor=qtd,
            motivo_status=None if qtd > 0 else "Nenhuma contratação registrada no período.",
        )


class PTI3TaxaAproveitamentoStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            """
            SELECT
                COUNT(*) FILTER (WHERE resultado_encaminhamento = 'Contratado') AS contratados,
                COALESCE(SUM(encaminhamentos) FILTER (WHERE tipo_atendimento = 'Encaminhamento a vaga'), 0) AS total_enc
            FROM vw_ind_pat_base
            WHERE data_atendimento BETWEEN %s AND %s
            """,
            [context.data_inicio, context.data_fim],
        )
        num = int(row.get("contratados") or 0)
        den = int(row.get("total_enc") or 0)
        if den == 0:
            return make_result(
                context,
                setores=["PAT"],
                data_referencia="C01 (data_atendimento)",
                status=IndicatorStatus.NAO_CALCULAVEL,
                numerador=num,
                denominador=0,
                motivo_status="Nenhum encaminhamento realizado no período (denominador zero).",
            )
        return make_result(
            context,
            setores=["PAT"],
            data_referencia="C01 (data_atendimento)",
            status=IndicatorStatus.OK,
            valor=_q2((Decimal(num) / Decimal(den)) * _HUNDRED),
            numerador=num,
            denominador=den,
        )


class PTI4TaxaPreenchimentoStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            """
            SELECT
                (SELECT COUNT(*) FROM vw_ind_pat_base
                 WHERE resultado_encaminhamento = 'Contratado' AND data_atendimento BETWEEN %s AND %s) AS preenchidas,
                (SELECT COALESCE(SUM(vagas_captadas), 0) FROM vw_ind_pat_base
                 WHERE tipo_atendimento = 'Captação de vaga' AND data_abertura BETWEEN %s AND %s) AS captadas
            """,
            [context.data_inicio, context.data_fim, context.data_inicio, context.data_fim],
        )
        num = int(row.get("preenchidas") or 0)
        den = int(row.get("captadas") or 0)
        if den == 0:
            return make_result(
                context,
                setores=["PAT"],
                data_referencia="C01 (preenchidas) / PT10 (captadas)",
                status=IndicatorStatus.NAO_CALCULAVEL,
                numerador=num,
                denominador=0,
                motivo_status="Nenhuma vaga captada no período (denominador zero).",
            )
        # Não limita artificialmente acima de 100% caso contratações venham de vagas de período anterior
        return make_result(
            context,
            setores=["PAT"],
            data_referencia="C01 (preenchidas) / PT10 (captadas)",
            status=IndicatorStatus.OK,
            valor=_q2((Decimal(num) / Decimal(den)) * _HUNDRED),
            numerador=num,
            denominador=den,
            limitacao="Pode exceder 100% quando há preenchimento de vagas abertas em período anterior.",
        )


class PTI5TempoPreenchimentoStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            """
            SELECT AVG((data_preenchimento - data_abertura)::numeric) AS media_dias, COUNT(*) AS qtd
            FROM vw_ind_pat_base
            WHERE data_preenchimento IS NOT NULL
              AND data_abertura IS NOT NULL
              AND data_preenchimento BETWEEN %s AND %s
            """,
            [context.data_inicio, context.data_fim],
        )
        qtd = int(row.get("qtd") or 0)
        if qtd == 0:
            return make_result(
                context,
                setores=["PAT"],
                data_referencia="PT11 (data_preenchimento)",
                status=IndicatorStatus.NAO_CALCULAVEL,
                denominador=0,
                motivo_status="Sem registros com PT10 e PT11 simultâneos (PEND-07: captação e encaminhamento sem vínculo direto).",
                limitacao="Requer associação explícita entre registro de captação (PT10) e contratação (PT11).",
            )
        return make_result(
            context,
            setores=["PAT"],
            data_referencia="PT11 (data_preenchimento)",
            status=IndicatorStatus.OK,
            valor=_q2(_d(row["media_dias"])),
            denominador=qtd,
        )


class PTI6RankingCBOStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        rows = query_port.fetch_grouped_metrics(
            """
            SELECT cbo_codigo, cbo_titulo, COALESCE(SUM(vagas_captadas), 0) AS total_vagas, COUNT(*) AS registros
            FROM vw_ind_pat_base
            WHERE tipo_atendimento = 'Captação de vaga'
              AND id_ocupacao_cbo IS NOT NULL
              AND data_abertura BETWEEN %s AND %s
            GROUP BY cbo_codigo, cbo_titulo
            ORDER BY total_vagas DESC, cbo_titulo ASC
            """,
            [context.data_inicio, context.data_fim],
        )
        if not rows:
            return make_result(
                context,
                setores=["PAT"],
                data_referencia="PT10 (data_abertura)",
                status=IndicatorStatus.SEM_DADOS,
                motivo_status="Nenhuma captação de vaga com CBO no período.",
            )
        grupos = [
            {
                "categoria": f"{r['cbo_codigo']} — {r['cbo_titulo']}",
                "valor": int(r["total_vagas"]),
                "registros": int(r["registros"]),
            }
            for r in rows
        ]
        return make_result(
            context,
            setores=["PAT"],
            data_referencia="PT10 (data_abertura)",
            status=IndicatorStatus.OK,
            valor=sum(int(r["total_vagas"]) for r in rows),
            grupos=grupos,
        )


class PTI7MotivosNaoContratacaoStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        rows = query_port.fetch_grouped_metrics(
            """
            SELECT motivo_nao_contratacao AS categoria, COUNT(*) AS qtd
            FROM vw_ind_pat_base
            WHERE resultado_encaminhamento = 'Não contratado'
              AND motivo_nao_contratacao IS NOT NULL
              AND data_atendimento BETWEEN %s AND %s
            GROUP BY motivo_nao_contratacao
            ORDER BY qtd DESC, motivo_nao_contratacao ASC
            """,
            [context.data_inicio, context.data_fim],
        )
        total = sum(int(r["qtd"]) for r in rows)
        if total == 0:
            return make_result(
                context,
                setores=["PAT"],
                data_referencia="C01 (data_atendimento)",
                status=IndicatorStatus.SEM_DADOS,
                denominador=0,
                motivo_status="Nenhum encaminhamento não contratado no período.",
            )
        grupos = [
            {
                "categoria": r["categoria"],
                "quantidade": int(r["qtd"]),
                "denominador": total,
                "valor": f"{_q2((Decimal(int(r['qtd'])) / Decimal(total)) * _HUNDRED):.2f}",
            }
            for r in rows
        ]
        return make_result(
            context,
            setores=["PAT"],
            data_referencia="C01 (data_atendimento)",
            status=IndicatorStatus.OK,
            denominador=total,
            grupos=grupos,
        )


class PTI8EmpresasParceirasStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            """
            SELECT COUNT(DISTINCT id_empresa) AS empresas
            FROM vw_ind_pat_base
            WHERE tipo_atendimento = 'Captação de vaga' AND data_abertura BETWEEN %s AND %s
            """,
            [context.data_inicio, context.data_fim],
        )
        qtd = int(row.get("empresas") or 0)
        return make_result(
            context,
            setores=["PAT"],
            data_referencia="PT10 (data_abertura)",
            status=IndicatorStatus.OK if qtd > 0 else IndicatorStatus.SEM_DADOS,
            valor=qtd,
            motivo_status=None if qtd > 0 else "Nenhuma empresa parceira com captação no período.",
        )


class PTI9PerfilSalarialStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        rows = query_port.fetch_grouped_metrics(
            """
            SELECT faixa_salarial AS categoria, COUNT(*) AS qtd
            FROM vw_ind_pat_base
            WHERE tipo_atendimento = 'Captação de vaga'
              AND faixa_salarial IS NOT NULL
              AND data_abertura BETWEEN %s AND %s
            GROUP BY faixa_salarial
            ORDER BY qtd DESC, faixa_salarial ASC
            """,
            [context.data_inicio, context.data_fim],
        )
        total = sum(int(r["qtd"]) for r in rows)
        if total == 0:
            return make_result(
                context,
                setores=["PAT"],
                data_referencia="PT10 (data_abertura)",
                status=IndicatorStatus.SEM_DADOS,
                denominador=0,
                motivo_status="Nenhuma captação de vaga com faixa salarial no período.",
            )
        grupos = [
            {
                "categoria": r["categoria"],
                "quantidade": int(r["qtd"]),
                "denominador": total,
                "valor": f"{_q2((Decimal(int(r['qtd'])) / Decimal(total)) * _HUNDRED):.2f}",
            }
            for r in rows
        ]
        return make_result(
            context,
            setores=["PAT"],
            data_referencia="PT10 (data_abertura)",
            status=IndicatorStatus.OK,
            denominador=total,
            grupos=grupos,
        )


# =============================================================================
# SEBRAE AQUI (SB-I1 a SB-I8)
# =============================================================================

class SBI1AtendimentosRealizadosStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            "SELECT COUNT(*) AS qtd FROM vw_ind_sebrae_base WHERE data_atendimento BETWEEN %s AND %s",
            [context.data_inicio, context.data_fim],
        )
        qtd = int(row.get("qtd") or 0)
        return make_result(
            context,
            setores=["SEBRAE"],
            data_referencia="C01 (data_atendimento)",
            status=IndicatorStatus.OK if qtd > 0 else IndicatorStatus.SEM_DADOS,
            valor=qtd,
            motivo_status=None if qtd > 0 else "Nenhum atendimento SEBRAE no período.",
        )


class SBI2MeisFormalizadosStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            """
            SELECT COUNT(*) AS qtd
            FROM vw_ind_sebrae_base
            WHERE formalizacao_concluida IS TRUE AND data_atendimento BETWEEN %s AND %s
            """,
            [context.data_inicio, context.data_fim],
        )
        qtd = int(row.get("qtd") or 0)
        return make_result(
            context,
            setores=["SEBRAE"],
            data_referencia="C01 (data_atendimento)",
            status=IndicatorStatus.OK if qtd > 0 else IndicatorStatus.SEM_DADOS,
            valor=qtd,
            motivo_status=None if qtd > 0 else "Nenhuma formalização concluída no período.",
        )


class SBI3ConversaoFormalizacaoStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            """
            SELECT
                COUNT(*) FILTER (WHERE formalizacao_concluida IS TRUE) AS formalizados,
                COUNT(*) FILTER (WHERE tema = 'Formalização') AS orientacoes_formalizacao
            FROM vw_ind_sebrae_base
            WHERE data_atendimento BETWEEN %s AND %s
            """,
            [context.data_inicio, context.data_fim],
        )
        num = int(row.get("formalizados") or 0)
        den = int(row.get("orientacoes_formalizacao") or 0)
        if den == 0:
            return make_result(
                context,
                setores=["SEBRAE"],
                data_referencia="C01 (data_atendimento)",
                status=IndicatorStatus.NAO_CALCULAVEL,
                numerador=num,
                denominador=0,
                motivo_status="Nenhum atendimento com tema 'Formalização' no período (denominador zero).",
            )
        return make_result(
            context,
            setores=["SEBRAE"],
            data_referencia="C01 (data_atendimento)",
            status=IndicatorStatus.OK,
            valor=_q2((Decimal(num) / Decimal(den)) * _HUNDRED),
            numerador=num,
            denominador=den,
        )


class SBI4CargaCapacitacaoStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            """
            SELECT COALESCE(SUM(carga_horaria_min), 0) AS total_min, COUNT(*) AS qtd
            FROM vw_ind_sebrae_base
            WHERE tipo_atendimento = 'Curso/oficina'
              AND carga_horaria_min IS NOT NULL
              AND data_atendimento BETWEEN %s AND %s
            """,
            [context.data_inicio, context.data_fim],
        )
        qtd = int(row.get("qtd") or 0)
        minutos = int(row.get("total_min") or 0)
        if qtd == 0:
            return make_result(
                context,
                setores=["SEBRAE"],
                data_referencia="C01 (data_atendimento)",
                status=IndicatorStatus.SEM_DADOS,
                valor=0,
                auxiliar={"horas": "0.00"},
                motivo_status="Nenhum curso/oficina com carga horária no período.",
            )
        horas = _q2(Decimal(minutos) / Decimal("60"))
        return make_result(
            context,
            setores=["SEBRAE"],
            data_referencia="C01 (data_atendimento)",
            status=IndicatorStatus.OK,
            valor=minutos,
            auxiliar={"horas": f"{horas:.2f}", "cursos": qtd},
        )


class SBI5ParticipantesCapacitadosStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            """
            SELECT COALESCE(SUM(participantes), 0) AS total_part, COUNT(*) AS qtd
            FROM vw_ind_sebrae_base
            WHERE tipo_atendimento IN ('Curso/oficina', 'Palestra', 'Feira/evento')
              AND participantes IS NOT NULL
              AND data_atendimento BETWEEN %s AND %s
            """,
            [context.data_inicio, context.data_fim],
        )
        qtd = int(row.get("qtd") or 0)
        if qtd == 0:
            return make_result(
                context,
                setores=["SEBRAE"],
                data_referencia="C01 (data_atendimento)",
                status=IndicatorStatus.SEM_DADOS,
                valor=0,
                motivo_status="Nenhum evento coletivo no período.",
            )
        return make_result(
            context,
            setores=["SEBRAE"],
            data_referencia="C01 (data_atendimento)",
            status=IndicatorStatus.OK,
            valor=int(row.get("total_part") or 0),
            auxiliar={"eventos": qtd},
        )


class SBI6DemandaTemaStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        rows = query_port.fetch_grouped_metrics(
            """
            SELECT tema AS categoria, COUNT(*) AS qtd
            FROM vw_ind_sebrae_base
            WHERE tema IS NOT NULL AND data_atendimento BETWEEN %s AND %s
            GROUP BY tema
            ORDER BY qtd DESC, tema ASC
            """,
            [context.data_inicio, context.data_fim],
        )
        total = sum(int(r["qtd"]) for r in rows)
        if total == 0:
            return make_result(
                context,
                setores=["SEBRAE"],
                data_referencia="C01 (data_atendimento)",
                status=IndicatorStatus.SEM_DADOS,
                denominador=0,
                motivo_status="Nenhum atendimento SEBRAE no período.",
            )
        grupos = [
            {
                "categoria": r["categoria"],
                "quantidade": int(r["qtd"]),
                "denominador": total,
                "valor": f"{_q2((Decimal(int(r['qtd'])) / Decimal(total)) * _HUNDRED):.2f}",
            }
            for r in rows
        ]
        return make_result(
            context,
            setores=["SEBRAE"],
            data_referencia="C01 (data_atendimento)",
            status=IndicatorStatus.OK,
            denominador=total,
            grupos=grupos,
        )


class SBI7NotaMediaSatisfacaoStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            """
            SELECT AVG(avaliacao) AS media, COUNT(avaliacao) AS qtd
            FROM vw_ind_sebrae_base
            WHERE avaliacao IS NOT NULL AND data_atendimento BETWEEN %s AND %s
            """,
            [context.data_inicio, context.data_fim],
        )
        qtd = int(row.get("qtd") or 0)
        if qtd == 0:
            return make_result(
                context,
                setores=["SEBRAE"],
                data_referencia="C01 (data_atendimento)",
                status=IndicatorStatus.SEM_DADOS,
                denominador=0,
                motivo_status="Nenhuma avaliação informada no período.",
            )
        return make_result(
            context,
            setores=["SEBRAE"],
            data_referencia="C01 (data_atendimento)",
            status=IndicatorStatus.OK,
            valor=_q2(_d(row["media"])),
            denominador=qtd,
        )


class SBI8TaxaRetornoStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            """
            SELECT
                COUNT(DISTINCT id_empresa) FILTER (WHERE COALESCE(atendimentos_anteriores, 0) >= 1) AS com_retorno,
                COUNT(DISTINCT id_empresa) AS total_empresas
            FROM vw_ind_sebrae_base
            WHERE data_atendimento BETWEEN %s AND %s
            """,
            [context.data_inicio, context.data_fim],
        )
        num = int(row.get("com_retorno") or 0)
        den = int(row.get("total_empresas") or 0)
        if den == 0:
            return make_result(
                context,
                setores=["SEBRAE"],
                data_referencia="C01 (data_atendimento)",
                status=IndicatorStatus.NAO_CALCULAVEL,
                numerador=0,
                denominador=0,
                motivo_status="Nenhuma empresa atendida pelo SEBRAE no período (denominador zero).",
            )
        return make_result(
            context,
            setores=["SEBRAE"],
            data_referencia="C01 (data_atendimento)",
            status=IndicatorStatus.OK,
            valor=_q2((Decimal(num) / Decimal(den)) * _HUNDRED),
            numerador=num,
            denominador=den,
        )


# =============================================================================
# INDICADORES CRUZADOS DE FOMENTO (IC-01 a IC-04 — exclui PROCON por RN28)
# =============================================================================

class IC01TrilhaSebraeBPStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            """
            SELECT
                (
                    SELECT COUNT(DISTINCT s.id_empresa)
                    FROM vw_ind_fomento_eventos s
                    WHERE s.setor_codigo = 'SEBRAE'
                      AND s.data_atendimento BETWEEN %s AND %s
                      AND EXISTS (
                          SELECT 1
                          FROM vw_ind_fomento_eventos b
                          WHERE b.id_empresa = s.id_empresa
                            AND b.tipo_evento = 'BP_CREDITO_LIBERADO'
                            AND b.data_liberacao > s.data_atendimento
                            AND b.data_liberacao <= %s
                      )
                ) AS empresas_financiadas,
                (
                    SELECT COUNT(DISTINCT id_empresa)
                    FROM vw_ind_fomento_eventos
                    WHERE setor_codigo = 'SEBRAE'
                      AND data_atendimento BETWEEN %s AND %s
                ) AS empresas_sebrae
            """,
            [
                context.data_inicio,
                context.data_fim,
                context.data_fim,
                context.data_inicio,
                context.data_fim,
            ],
        )
        num = int(row.get("empresas_financiadas") or 0)
        den = int(row.get("empresas_sebrae") or 0)
        if den == 0:
            return make_result(
                context,
                setores=["SEBRAE", "BP"],
                data_referencia="C01 (SEBRAE) -> BP08 > C01_SEBRAE",
                status=IndicatorStatus.NAO_CALCULAVEL,
                numerador=0,
                denominador=0,
                motivo_status="Nenhuma empresa atendida pelo SEBRAE no período (denominador zero).",
            )
        return make_result(
            context,
            setores=["SEBRAE", "BP"],
            data_referencia="C01 (SEBRAE) -> BP08 > C01_SEBRAE",
            status=IndicatorStatus.OK,
            valor=_q2((Decimal(num) / Decimal(den)) * _HUNDRED),
            numerador=num,
            denominador=den,
        )


class IC02RetornoEmpregoCreditoStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            """
            SELECT
                (
                    SELECT COALESCE(SUM(p.vagas_captadas), 0)
                    FROM vw_ind_fomento_eventos p
                    WHERE p.tipo_evento = 'PAT_CAPTACAO_VAGA'
                      AND p.data_abertura_vaga BETWEEN %s AND %s
                      AND EXISTS (
                          SELECT 1
                          FROM vw_ind_fomento_eventos b
                          WHERE b.id_empresa = p.id_empresa
                            AND b.tipo_evento = 'BP_CREDITO_LIBERADO'
                            AND b.data_liberacao < p.data_abertura_vaga
                      )
                ) AS vagas_pos_credito,
                (
                    SELECT COALESCE(SUM(b.valor_liberado), 0)
                    FROM vw_ind_fomento_eventos b
                    WHERE b.tipo_evento = 'BP_CREDITO_LIBERADO'
                      AND b.data_liberacao BETWEEN %s AND %s
                ) AS credito_liberado
            """,
            [context.data_inicio, context.data_fim, context.data_inicio, context.data_fim],
        )
        vagas = int(row.get("vagas_pos_credito") or 0)
        credito = _d(row.get("credito_liberado"))
        if credito <= 0:
            return make_result(
                context,
                setores=["BP", "PAT"],
                data_referencia="PT10 > BP08",
                status=IndicatorStatus.NAO_CALCULAVEL,
                numerador=vagas,
                denominador=Decimal("0.00"),
                motivo_status="Volume de crédito liberado igual a zero no período (denominador zero).",
            )
        val = _q2(Decimal(vagas) / (credito / _HUNDRED_THOUSAND))
        return make_result(
            context,
            setores=["BP", "PAT"],
            data_referencia="PT10 > BP08",
            status=IndicatorStatus.OK,
            valor=val,
            numerador=vagas,
            denominador=_q2(credito),
            limitacao="Associação temporal (PT10 > BP08); não comprova causalidade isolada.",
        )


class IC03JornadaCompletaStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            """
            SELECT COUNT(DISTINCT s.id_empresa) AS empresas_jornada
            FROM vw_ind_fomento_eventos s
            WHERE s.setor_codigo = 'SEBRAE'
              AND s.data_atendimento BETWEEN %s AND %s
              AND EXISTS (
                  SELECT 1
                  FROM vw_ind_fomento_eventos b
                  WHERE b.id_empresa = s.id_empresa
                    AND b.tipo_evento = 'BP_CREDITO_LIBERADO'
                    AND b.data_liberacao > s.data_atendimento
                    AND b.data_liberacao <= %s
                    AND EXISTS (
                        SELECT 1
                        FROM vw_ind_fomento_eventos p
                        WHERE p.id_empresa = s.id_empresa
                          AND p.setor_codigo = 'PAT'
                          AND p.data_atendimento > b.data_liberacao
                          AND p.data_atendimento <= %s
                    )
              )
            """,
            [context.data_inicio, context.data_fim, context.data_fim, context.data_fim],
        )
        qtd = int(row.get("empresas_jornada") or 0)
        return make_result(
            context,
            setores=["SEBRAE", "BP", "PAT"],
            data_referencia="SEBRAE (C01) < BP (BP08 liberado) < PAT (C01)",
            status=IndicatorStatus.OK if qtd > 0 else IndicatorStatus.SEM_DADOS,
            valor=qtd,
            motivo_status=None if qtd > 0 else "Nenhuma empresa completou a jornada cronológica no período.",
        )


class IC04EmpresasMultissetoriaisStrategy:
    def calculate(self, context: IndicatorContext, query_port: IndicatorQueryPort) -> IndicatorResult:
        row = query_port.fetch_scalar_metrics(
            """
            WITH por_empresa AS (
                SELECT id_empresa, COUNT(DISTINCT setor_codigo) AS qtd_setores
                FROM vw_ind_fomento_eventos
                WHERE data_atendimento BETWEEN %s AND %s
                GROUP BY id_empresa
            )
            SELECT
                COUNT(*) AS total_empresas,
                COUNT(*) FILTER (WHERE qtd_setores >= 2) AS multissetoriais,
                COUNT(*) FILTER (WHERE qtd_setores = 1) AS um_setor,
                COUNT(*) FILTER (WHERE qtd_setores = 2) AS dois_setores,
                COUNT(*) FILTER (WHERE qtd_setores = 3) AS tres_setores
            FROM por_empresa
            """,
            [context.data_inicio, context.data_fim],
        )
        total = int(row.get("total_empresas") or 0)
        multi = int(row.get("multissetoriais") or 0)
        if total == 0:
            return make_result(
                context,
                setores=["SEBRAE", "BP", "PAT"],
                data_referencia="C01 (data_atendimento, excluindo PROCON)",
                status=IndicatorStatus.NAO_CALCULAVEL,
                numerador=0,
                denominador=0,
                motivo_status="Nenhuma empresa atendida nos setores de fomento no período.",
            )
        pct = _q2((Decimal(multi) / Decimal(total)) * _HUNDRED)
        return make_result(
            context,
            setores=["SEBRAE", "BP", "PAT"],
            data_referencia="C01 (data_atendimento, excluindo PROCON)",
            status=IndicatorStatus.OK,
            valor=pct,
            numerador=multi,
            denominador=total,
            auxiliar={
                "total_empresas": total,
                "exatamente_1_setor": int(row.get("um_setor") or 0),
                "exatamente_2_setores": int(row.get("dois_setores") or 0),
                "tres_setores": int(row.get("tres_setores") or 0),
            },
        )


INDICATOR_STRATEGY_REGISTRY: dict[str, IndicatorStrategy] = {
    "BP-I1": BPI1VolumeCreditoStrategy(),
    "BP-I2": BPI2TicketMedioStrategy(),
    "BP-I3": BPI3TaxaConversaoStrategy(),
    "BP-I4": BPI4TempoAnaliseStrategy(),
    "BP-I5": BPI5TempoLiberacaoStrategy(),
    "BP-I6": BPI6IndeferimentoMotivoStrategy(),
    "BP-I7": BPI7DistribuicaoFinalidadeStrategy(),
    "BP-I8": BPI8OcupacoesPor100kStrategy(),
    "BP-I9": BPI9CreditoPorRamoStrategy(),
    "PT-I1": PTI1VagasCaptadasStrategy(),
    "PT-I2": PTI2VagasPreenchidasStrategy(),
    "PT-I3": PTI3TaxaAproveitamentoStrategy(),
    "PT-I4": PTI4TaxaPreenchimentoStrategy(),
    "PT-I5": PTI5TempoPreenchimentoStrategy(),
    "PT-I6": PTI6RankingCBOStrategy(),
    "PT-I7": PTI7MotivosNaoContratacaoStrategy(),
    "PT-I8": PTI8EmpresasParceirasStrategy(),
    "PT-I9": PTI9PerfilSalarialStrategy(),
    "SB-I1": SBI1AtendimentosRealizadosStrategy(),
    "SB-I2": SBI2MeisFormalizadosStrategy(),
    "SB-I3": SBI3ConversaoFormalizacaoStrategy(),
    "SB-I4": SBI4CargaCapacitacaoStrategy(),
    "SB-I5": SBI5ParticipantesCapacitadosStrategy(),
    "SB-I6": SBI6DemandaTemaStrategy(),
    "SB-I7": SBI7NotaMediaSatisfacaoStrategy(),
    "SB-I8": SBI8TaxaRetornoStrategy(),
    "IC-01": IC01TrilhaSebraeBPStrategy(),
    "IC-02": IC02RetornoEmpregoCreditoStrategy(),
    "IC-03": IC03JornadaCompletaStrategy(),
    "IC-04": IC04EmpresasMultissetoriaisStrategy(),
}
