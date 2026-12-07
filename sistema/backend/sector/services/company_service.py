"""Serviço centralizado de cadastro, consulta por CNPJ e prevenção de duplicidade de Empresas."""

from __future__ import annotations

from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Q, QuerySet
from rest_framework.exceptions import ValidationError

from sector.cnpj import format_cnpj, normalize_cnpj, validate_cnpj
from sector.domain.catalog_definitions import OFFICIAL_RAMOS_ATIVIDADE
from sector.models import CodigoSetor, Empresa
from users.models import NivelAcesso, Users
from users.policies import can_access_procon_records

from .company_history_service import CompanyHistoryService


class CompanyService:
    """Gerencia consulta, reutilização e criação concorrente-segura de Empresas (RF29, RF30, RN21, RNF13)."""

    def __init__(self, *, history_service: CompanyHistoryService | None = None) -> None:
        self.history_service = history_service or CompanyHistoryService()

    def list_authorized_companies(
        self,
        *,
        user: Users,
        cnpj_filter: str | None = None,
        search: str | None = None,
    ) -> QuerySet[Empresa]:
        qs = Empresa.objects.all().order_by("razao_social", "id")

        if user.nivel_acesso != NivelAcesso.SECRETARIO:
            if not user.id_setor_id:
                return Empresa.objects.none()
            # Gestor e Colaborador não veem empresas que possuam exclusivamente registros do PROCON
            if can_access_procon_records(user):
                qs = qs.filter(atendimentos__setor_id=user.id_setor_id).distinct()
            else:
                qs = (
                    qs.filter(atendimentos__isnull=False)
                    .exclude(
                        ~Q(atendimentos__setor__codigo__in=[CodigoSetor.BP, CodigoSetor.PAT, CodigoSetor.SEBRAE])
                    )
                    .filter(atendimentos__setor__codigo__in=[CodigoSetor.BP, CodigoSetor.PAT, CodigoSetor.SEBRAE])
                    .distinct()
                )

        if cnpj_filter:
            normalized = normalize_cnpj(cnpj_filter)
            qs = qs.filter(cnpj=normalized)

        if search:
            term = search.strip()
            norm_term = normalize_cnpj(term)
            qs = qs.filter(Q(razao_social__icontains=term) | Q(cnpj__icontains=norm_term))

        return qs

    def lookup_by_cnpj(self, *, user: Users, raw_cnpj: str | None) -> dict[str, Any]:
        """Consulta empresa pelo CNPJ com normalização, validação oficial e proteção do PROCON."""
        try:
            cnpj = validate_cnpj(raw_cnpj)
        except DjangoValidationError as exc:
            raise ValidationError({"cnpj": exc.messages}) from exc

        empresa = Empresa.objects.filter(cnpj=cnpj).first()
        if empresa is None:
            return {
                "encontrada": False,
                "cnpj": cnpj,
                "cnpj_formatado": format_cnpj(cnpj),
                "empresa": None,
                "setores_atendidos": [],
                "aviso_outros_setores": None,
                "historico_resumido": [],
            }

        authorized_atendimentos = list(
            self.history_service.get_authorized_queryset(user=user, empresa=empresa)[:10]
        )

        # Segurança RNF17 / RN22: se a empresa possui exclusivamente registros do PROCON
        # e o usuário não tem autorização ao PROCON, não revelar existência prévia de reclamações.
        if not authorized_atendimentos and not can_access_procon_records(user):
            return {
                "encontrada": True,
                "cnpj": empresa.cnpj,
                "cnpj_formatado": format_cnpj(empresa.cnpj),
                "empresa": {
                    "id": empresa.pk,
                    "cnpj": empresa.cnpj,
                    "cnpj_formatado": format_cnpj(empresa.cnpj),
                    "razao_social": empresa.razao_social,
                    "ramo_atividade": empresa.ramo_atividade,
                },
                "setores_atendidos": [],
                "aviso_outros_setores": None,
                "historico_resumido": [],
            }

        sectors_summary = self.history_service.get_authorized_sectors_summary(
            user=user,
            empresa=empresa,
        )
        warning = self.history_service.build_previous_warning(user=user, empresa=empresa)
        history_items = self.history_service.serialize_history_items(
            user=user,
            atendimentos=authorized_atendimentos,
        )

        return {
            "encontrada": True,
            "cnpj": empresa.cnpj,
            "cnpj_formatado": format_cnpj(empresa.cnpj),
            "empresa": {
                "id": empresa.pk,
                "cnpj": empresa.cnpj,
                "cnpj_formatado": format_cnpj(empresa.cnpj),
                "razao_social": empresa.razao_social,
                "ramo_atividade": empresa.ramo_atividade,
            },
            "setores_atendidos": sectors_summary,
            "aviso_outros_setores": warning,
            "historico_resumido": history_items,
        }

    def resolve_or_create_in_transaction(
        self,
        *,
        raw_cnpj: str | None,
        razao_social: str | None = None,
        ramo_atividade: str | None = None,
    ) -> tuple[Empresa, bool]:
        """Localiza ou cadastra Empresa dentro da transação (RNF13), prevenindo duplicidade concorrente."""
        try:
            cnpj = validate_cnpj(raw_cnpj)
        except DjangoValidationError as exc:
            raise ValidationError({"empresa": {"cnpj": exc.messages}}) from exc

        razao = str(razao_social or "").strip()
        ramo = str(ramo_atividade or "").strip()

        existing = Empresa.objects.select_for_update().filter(cnpj=cnpj).first()
        if existing is not None:
            self._validate_non_divergent_reuse(existing=existing, razao_social=razao, ramo_atividade=ramo)
            return existing, False

        self._validate_new_company_fields(razao_social=razao, ramo_atividade=ramo)

        try:
            with transaction.atomic():
                created = Empresa.objects.create(
                    cnpj=cnpj,
                    razao_social=razao,
                    ramo_atividade=ramo,
                )
                return created, True
        except IntegrityError:
            # Concorrência simultânea: outro colaborador comitou o mesmo CNPJ neste instante
            concurrent = Empresa.objects.select_for_update().get(cnpj=cnpj)
            self._validate_non_divergent_reuse(existing=concurrent, razao_social=razao, ramo_atividade=ramo)
            return concurrent, False

    @staticmethod
    def _validate_new_company_fields(*, razao_social: str, ramo_atividade: str) -> None:
        errors: dict[str, list[str]] = {}
        if not razao_social:
            errors["razao_social"] = ["Informe a razão social para cadastrar a nova empresa."]
        if not ramo_atividade or ramo_atividade not in OFFICIAL_RAMOS_ATIVIDADE:
            errors["ramo_atividade"] = ["Selecione um ramo de atividade oficial válido."]
        if errors:
            raise ValidationError({"empresa": errors})

    @staticmethod
    def _validate_non_divergent_reuse(
        *,
        existing: Empresa,
        razao_social: str,
        ramo_atividade: str,
    ) -> None:
        """Impede sobrescrita silenciosa e rejeita divergência explícita de dados cadastrais."""
        if razao_social and razao_social.casefold() != existing.razao_social.strip().casefold():
            raise ValidationError(
                {
                    "empresa": {
                        "razao_social": [
                            "O CNPJ já está cadastrado com outra razão social. Utilize o cadastro existente sem sobrescrevê-lo."
                        ]
                    }
                }
            )
        if ramo_atividade and ramo_atividade != existing.ramo_atividade:
            raise ValidationError(
                {
                    "empresa": {
                        "ramo_atividade": [
                            "O CNPJ já está cadastrado com outro ramo de atividade. O atendimento herda o ramo oficial da empresa."
                        ]
                    }
                }
            )
