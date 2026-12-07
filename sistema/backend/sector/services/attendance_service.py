"""Fachada operacional de Atendimentos (coordena configuração, registro e consulta segura)."""

from __future__ import annotations

from datetime import date
from functools import wraps
import logging
import time
from typing import TYPE_CHECKING, Any

from django.db import transaction
from django.db.models import QuerySet
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from sector.cnpj import format_cnpj
from sector.domain.catalog_definitions import OFFICIAL_DESFECHOS
from sector.models import (
    Atendimento,
    CampoSetor,
    CodigoSetor,
    Empresa,
    OcupacaoCBO,
    TipoDadoCampo,
    ValorCampoAtendimento,
)
from users.models import NivelAcesso, Users
from users.policies import can_access_procon_records

from .field_configuration_service import FieldConfigurationService

if TYPE_CHECKING:
    from sector.processors import AttendanceCommand, AttendanceResult


logger = logging.getLogger("sigdei.operational")


def monitor_operational_step(operation_name: str):
    """Decorator GoF para telemetria de latência operacional sem expor payloads sensíveis/PROCON."""

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start = time.perf_counter()
            try:
                return func(*args, **kwargs)
            finally:
                elapsed_ms = round((time.perf_counter() - start) * 1000, 2)
                logger.info("op=%s elapsed_ms=%s", operation_name, elapsed_ms)

        return wrapper

    return decorator


class AttendanceService:
    """Fachada operacional para configuração, registro e consulta segregada de atendimentos."""

    def __init__(
        self,
        *,
        config_service: FieldConfigurationService | None = None,
    ) -> None:
        self.config_service = config_service or FieldConfigurationService()

    @monitor_operational_step("attendance_register")
    def register_attendance(
        self,
        *,
        user: Users,
        payload: dict[str, Any],
        idempotency_key: str | None = None,
        ip_origem: str | None = None,
    ) -> AttendanceResult:
        if not isinstance(payload, dict):
            raise ValidationError({"erro": "Payload inválido para registro de atendimento."})

        requested_sector_code = payload.get("setor_codigo")
        if requested_sector_code is None and isinstance(payload.get("setor"), str):
            requested_sector_code = payload.get("setor")

        # Setor é sempre resolvido/validado no backend (RN23)
        setor = self.config_service.resolve_operational_sector(
            user=user,
            requested_sector_code=requested_sector_code,
        )

        empresa_payload = payload.get("empresa")
        if not isinstance(empresa_payload, dict):
            raise ValidationError({"empresa": {"cnpj": ["Informe os dados da empresa (CNPJ)."]}})

        from sector.factories import AttendanceProcessorFactory
        from sector.processors import AttendanceCommand

        command = AttendanceCommand(
            user=user,
            setor=setor,
            cnpj=str(empresa_payload.get("cnpj") or ""),
            razao_social=empresa_payload.get("razao_social"),
            ramo_atividade=empresa_payload.get("ramo_atividade"),
            data_atendimento=payload.get("data_atendimento"),
            desfecho=payload.get("desfecho"),
            campos_especificos=payload.get("campos_especificos") or {},
            idempotency_key=idempotency_key or payload.get("idempotency_key"),
            ip_origem=ip_origem,
        )

        processor = AttendanceProcessorFactory.create_for_sector(setor.codigo)
        return processor.process(command)

    def list_authorized_attendances(
        self,
        *,
        user: Users,
        setor_codigo: str | None = None,
        data_inicio: str | None = None,
        data_fim: str | None = None,
        cnpj: str | None = None,
    ) -> QuerySet[Atendimento]:
        qs = (
            Atendimento.objects.select_related("empresa", "setor", "colaborador")
            .prefetch_related("valores_campos__campo", "valores_campos__valor_cbo")
            .order_by("-data_atendimento", "-id")
        )

        if user.nivel_acesso != NivelAcesso.SECRETARIO:
            if not user.id_setor_id:
                return Atendimento.objects.none()
            if setor_codigo and setor_codigo.strip().upper() != user.id_setor.codigo:
                raise PermissionDenied("Não é permitido filtrar atendimentos de outro setor.")
            qs = qs.filter(setor_id=user.id_setor_id)
        elif setor_codigo:
            qs = qs.filter(setor__codigo=setor_codigo.strip().upper())

        if not can_access_procon_records(user):
            qs = qs.exclude(setor__codigo=CodigoSetor.PROCON)

        if data_inicio:
            try:
                qs = qs.filter(data_atendimento__gte=date.fromisoformat(data_inicio.strip()))
            except ValueError as exc:
                raise ValidationError({"data_inicio": "Data inicial inválida (AAAA-MM-DD)."}) from exc

        if data_fim:
            try:
                qs = qs.filter(data_atendimento__lte=date.fromisoformat(data_fim.strip()))
            except ValueError as exc:
                raise ValidationError({"data_fim": "Data final inválida (AAAA-MM-DD)."}) from exc

        if cnpj:
            from sector.cnpj import normalize_cnpj

            qs = qs.filter(empresa__cnpj=normalize_cnpj(cnpj))

        return qs

    @transaction.atomic
    def update_attendance(
        self,
        *,
        user: Users,
        atendimento_id: int,
        payload: dict[str, Any],
    ) -> Atendimento:
        """Permite atualizar somente o desfecho (e vagas preenchidas em atendimentos do PAT)."""
        if not isinstance(payload, dict) or not payload:
            raise ValidationError({"erro": "Informe os dados para atualização do atendimento."})

        atendimento = (
            self.list_authorized_attendances(user=user)
            .filter(pk=atendimento_id)
            .first()
        )
        if atendimento is None:
            raise NotFound("Atendimento não encontrado ou não autorizado para o seu perfil/setor.")

        is_pat = atendimento.setor.codigo == CodigoSetor.PAT
        allowed_keys = {"desfecho", "vagas_preenchidas"} if is_pat else {"desfecho"}
        extra_keys = set(payload.keys()) - allowed_keys
        if extra_keys:
            msg = (
                "No PAT, somente o desfecho e a quantidade de vagas preenchidas podem ser atualizados."
                if is_pat
                else "Somente o desfecho do atendimento pode ser atualizado."
            )
            raise ValidationError({"erro": msg})

        if "desfecho" in payload:
            desfecho = str(payload.get("desfecho") or "").strip()
            if desfecho not in OFFICIAL_DESFECHOS:
                raise ValidationError({"desfecho": ["Desfecho inválido. Selecione uma opção oficial."]})
            atendimento.desfecho = desfecho
            atendimento.save(update_fields=["desfecho"])

        if is_pat and "vagas_preenchidas" in payload:
            raw_vagas = payload.get("vagas_preenchidas")
            campo_pt12, _ = CampoSetor.objects.get_or_create(
                setor=atendimento.setor,
                codigo="PT12",
                defaults={
                    "nome": "Vagas preenchidas",
                    "descricao": "Quantidade de vagas preenchidas informada na consulta do atendimento do PAT.",
                    "tipo_dado": TipoDadoCampo.INTEIRO,
                    "obrigatorio": False,
                    "automatico": False,
                    "ordem": 12,
                    "ativo": True,
                },
            )
            if raw_vagas is None or str(raw_vagas).strip() == "":
                ValorCampoAtendimento.objects.filter(atendimento=atendimento, campo=campo_pt12).delete()
            else:
                if isinstance(raw_vagas, bool):
                    raise ValidationError({"vagas_preenchidas": ["Informe um número inteiro maior ou igual a zero."]})
                try:
                    vagas_int = int(str(raw_vagas).strip())
                except (TypeError, ValueError) as exc:
                    raise ValidationError(
                        {"vagas_preenchidas": ["Informe um número inteiro maior ou igual a zero."]}
                    ) from exc
                if vagas_int < 0:
                    raise ValidationError({"vagas_preenchidas": ["A quantidade de vagas preenchidas não pode ser negativa."]})
                ValorCampoAtendimento.objects.update_or_create(
                    atendimento=atendimento,
                    campo=campo_pt12,
                    defaults={
                        "valor_inteiro": vagas_int,
                        "valor_texto": None,
                        "valor_decimal": None,
                        "valor_data": None,
                        "valor_booleano": None,
                        "valor_cbo": None,
                    },
                )

        return (
            Atendimento.objects.select_related("empresa", "setor", "colaborador")
            .prefetch_related("valores_campos__campo", "valores_campos__valor_cbo")
            .get(pk=atendimento.pk)
        )

    @staticmethod
    def serialize_attendance_detail(atendimento: Atendimento) -> dict[str, Any]:
        valores: dict[str, Any] = {}
        for item in atendimento.valores_campos.select_related("campo", "valor_cbo").all():
            native = item.valor_nativo
            if isinstance(native, OcupacaoCBO):
                valores[item.campo.codigo] = {
                    "id_ocupacao": native.id_ocupacao,
                    "codigo": native.codigo,
                    "titulo": native.titulo,
                }
            elif hasattr(native, "isoformat"):
                valores[item.campo.codigo] = native.isoformat()
            elif native is not None:
                valores[item.campo.codigo] = str(native) if item.campo.tipo_dado in {"decimal", "monetario"} else native

        return {
            "id": atendimento.pk,
            "data_atendimento": atendimento.data_atendimento.isoformat(),
            "desfecho": atendimento.desfecho,
            "setor": {
                "id_setor": atendimento.setor.id_setor,
                "codigo": atendimento.setor.codigo,
                "nome": atendimento.setor.nome,
            },
            "colaborador": {
                "id": atendimento.colaborador.id_usuario,
                "nome": atendimento.colaborador.nome,
                "matricula": atendimento.colaborador.matricula,
            },
            "empresa": {
                "id": atendimento.empresa.pk,
                "cnpj": atendimento.empresa.cnpj,
                "cnpj_formatado": format_cnpj(atendimento.empresa.cnpj),
                "razao_social": atendimento.empresa.razao_social,
                "ramo_atividade": atendimento.empresa.ramo_atividade,
            },
            "campos_especificos": valores,
            "vagas_preenchidas": valores.get("PT12") if atendimento.setor.codigo == CodigoSetor.PAT else None,
            "criado_em": atendimento.criado_em.isoformat(),
        }
