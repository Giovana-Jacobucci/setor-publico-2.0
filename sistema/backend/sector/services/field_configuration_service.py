"""Serviço de configuração do formulário dinâmico único de atendimentos (RF38, RF39)."""

from __future__ import annotations

from typing import Any

from rest_framework.exceptions import PermissionDenied, ValidationError

from sector.domain.catalog_definitions import OFFICIAL_DESFECHOS, OFFICIAL_RAMOS_ATIVIDADE
from sector.models import CampoSetor, CodigoSetor, OcupacaoCBO, Sector, TipoDadoCampo
from users.models import NivelAcesso, Users


class FieldConfigurationService:
    """Entrega ao frontend a configuração autorizada do núcleo comum e campos específicos do setor."""

    def resolve_operational_sector(
        self,
        *,
        user: Users,
        requested_sector_code: str | None = None,
    ) -> Sector:
        """Determina o setor operacional no backend (RN23). Nunca confia em setor arbitrário do frontend."""
        if user.nivel_acesso != NivelAcesso.SECRETARIO:
            if not user.id_setor_id or not user.id_setor.ativo:
                raise PermissionDenied("Seu usuário não possui setor ativo vinculado para registrar atendimentos.")
            if requested_sector_code and requested_sector_code.strip().upper() != user.id_setor.codigo:
                raise PermissionDenied("Não é permitido registrar ou configurar atendimentos para outro setor.")
            return user.id_setor

        # Secretário: se possui setor de lotação usa-o como padrão, ou aceita seleção explícita apenas se Secretário
        if requested_sector_code:
            code = requested_sector_code.strip().upper()
            sector = Sector.objects.filter(codigo=code, ativo=True).first()
            if sector is None:
                raise ValidationError({"setor": "Setor informado é inválido ou está inativo."})
            return sector

        if user.id_setor_id and user.id_setor.ativo:
            return user.id_setor

        raise ValidationError(
            {"setor": "Informe o código do setor operacional (BP, PAT, SEBRAE ou PROCON)."}
        )

    def get_dynamic_form_configuration(
        self,
        *,
        user: Users,
        requested_sector_code: str | None = None,
    ) -> dict[str, Any]:
        # Para Secretário sem setor vinculado, usa o primeiro setor ativo para renderização inicial se não informado
        if (
            user.nivel_acesso == NivelAcesso.SECRETARIO
            and not requested_sector_code
            and not user.id_setor_id
        ):
            sector = Sector.objects.filter(ativo=True).order_by("codigo").first()
            if sector is None:  # pragma: no cover
                raise ValidationError({"setor": "Nenhum setor ativo configurado no banco."})
        else:
            sector = self.resolve_operational_sector(
                user=user,
                requested_sector_code=requested_sector_code,
            )

        campos = list(
            CampoSetor.objects.filter(setor=sector, ativo=True)
            .exclude(codigo__in=["PT08", "PT09", "PT12"])
            .order_by("ordem", "codigo")
        )
        has_cbo = any(c.tipo_dado == TipoDadoCampo.REFERENCIA_DOMINIO for c in campos)
        cbos = (
            list(
                OcupacaoCBO.objects.filter(ativo=True)
                .order_by("titulo")
                .values("id_ocupacao", "codigo", "titulo", "familia")
            )
            if has_cbo
            else []
        )

        setores_disponiveis = (
            list(Sector.objects.filter(ativo=True).order_by("codigo").values("id_setor", "codigo", "nome"))
            if user.nivel_acesso == NivelAcesso.SECRETARIO
            else [{"id_setor": sector.id_setor, "codigo": sector.codigo, "nome": sector.nome}]
        )

        return {
            "usuario": {
                "id": user.id_usuario,
                "nome": user.nome,
                "matricula": user.matricula,
                "nivel_acesso": user.nivel_acesso,
            },
            "setor": {
                "id_setor": sector.id_setor,
                "codigo": sector.codigo,
                "nome": sector.nome,
                "escopo_reduzido": sector.escopo_reduzido,
                "requer_sigilo_cnpj": sector.requer_sigilo_cnpj,
            },
            "pode_selecionar_setor": user.nivel_acesso == NivelAcesso.SECRETARIO,
            "setores_disponiveis": setores_disponiveis,
            "nucleo_comum": {
                "ramos_atividade": list(OFFICIAL_RAMOS_ATIVIDADE),
                "desfechos": list(OFFICIAL_DESFECHOS),
            },
            "campos_especificos": [
                {
                    "id_campo": c.id_campo,
                    "codigo": c.codigo,
                    "nome": c.nome,
                    "descricao": c.descricao,
                    "tipo_dado": c.tipo_dado,
                    "obrigatorio": c.obrigatorio,
                    "automatico": c.automatico,
                    "condicao_obrigatoria": c.condicao_obrigatoria,
                    "validacao": c.validacao,
                    "dominio_valores": c.dominio_valores,
                    "ordem": c.ordem,
                }
                for c in campos
            ],
            "ocupacoes_cbo": cbos,
            "aviso_procon": (
                "Registros do PROCON seguem sigilo estrito (RNF17 / RN22) e não compõem indicadores de fomento."
                if sector.codigo == CodigoSetor.PROCON
                else None
            ),
        }
