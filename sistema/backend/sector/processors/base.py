"""Template Method (GoF) para processamento transacional de atendimentos no SIGDEI."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any
import uuid

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from sector.cnpj import format_cnpj, validate_cnpj
from sector.domain.catalog_definitions import OFFICIAL_DESFECHOS
from sector.events import AttendanceRegistered, DomainEventBus, get_default_event_bus
from sector.models import (
    Atendimento,
    CampoSetor,
    Empresa,
    OcupacaoCBO,
    Sector,
    TipoDadoCampo,
    ValorCampoAtendimento,
)
from sector.services.company_history_service import CompanyHistoryService
from sector.services.company_service import CompanyService
from sector.strategies import SectorValidationStrategy, get_sector_validation_strategy
from sector.strategies.sector_validation import SectorStrategyContext
from sector.validators import DynamicFieldValidator
from users.models import Users
from users.services.audit_service import DatabaseSecurityAuditLogger, SecurityAuditLogger


@dataclass(frozen=True)
class AttendanceCommand:
    """Entrada tipada para o Template Method de registro de atendimento."""

    user: Users
    setor: Sector
    cnpj: str
    razao_social: str | None
    ramo_atividade: str | None
    data_atendimento: date | str | None
    desfecho: str | None
    campos_especificos: dict[str, Any]
    idempotency_key: str | None = None
    ip_origem: str | None = None


@dataclass(frozen=True)
class AttendanceResult:
    """Saída autorizada após commit efetivo."""

    atendimento: Atendimento
    empresa: Empresa
    empresa_criada: bool
    valores_registrados: dict[str, Any]
    aviso_outros_setores: str | None
    reused_idempotent: bool = False


class BaseAttendanceProcessor:
    """Define o algoritmo invariável de registro de atendimentos (Template Method)."""

    expected_sector_code: str = ""

    def __init__(
        self,
        *,
        company_service: CompanyService | None = None,
        history_service: CompanyHistoryService | None = None,
        field_validator: DynamicFieldValidator | None = None,
        audit_logger: SecurityAuditLogger | None = None,
        event_bus: DomainEventBus | None = None,
        validation_strategy: SectorValidationStrategy | None = None,
    ) -> None:
        self.company_service = company_service or CompanyService()
        self.history_service = history_service or CompanyHistoryService()
        self.field_validator = field_validator or DynamicFieldValidator()
        self.audit_logger = audit_logger or DatabaseSecurityAuditLogger()
        self.event_bus = event_bus or get_default_event_bus()
        self._validation_strategy = validation_strategy

    def process(self, command: AttendanceCommand) -> AttendanceResult:
        """Template Method: sequência fixa e inalterável de 16 etapas."""
        # 1 e 2. Autenticação, conta ativa, primeiro acesso e autorização setorial
        self._validate_actor_and_authorization(command)
        # 3. Identificação do setor correspondente ao processador
        self._validate_sector(command.setor)
        # 4. Validação do núcleo comum (data, desfecho)
        data_atend, desfecho = self._validate_common_core(command)
        # 5. Normalização e validação do CNPJ
        cnpj_norm = self._validate_cnpj(command.cnpj)
        # 6. Carregamento da configuração ativa do setor no PostgreSQL
        campos_config = self._load_sector_fields(command.setor)
        # 7. Validação configurável (Composite) dos campos específicos
        validated_values, _ = self.field_validator.validate(
            setor=command.setor,
            data_atendimento=data_atend,
            desfecho=desfecho,
            raw_campos=command.campos_especificos,
            campos_config=campos_config,
        )

        # Idempotência prévia para clique duplo/repetição técnica
        clean_idem = (command.idempotency_key or "").strip()[:64] or None
        if clean_idem:
            existing_idem = (
                Atendimento.objects.select_related("empresa", "setor", "colaborador")
                .filter(chave_idempotencia=clean_idem)
                .first()
            )
            if existing_idem is not None:
                if existing_idem.setor_id != command.setor.pk or existing_idem.colaborador_id != command.user.pk:
                    raise ValidationError({"idempotency_key": "Chave de idempotência já utilizada por outro contexto."})
                return self._build_existing_result(existing_idem, command.user)

        # 8. Hook pré-transacional para especialização de subclasses
        validated_values = self.before_transaction(command, validated_values)

        correlation_id = uuid.uuid4().hex
        # 9 a 14. Transação atômica no PostgreSQL (RNF13)
        try:
            with transaction.atomic():
                # 10. Localizar ou cadastrar empresa dentro da transação
                empresa, empresa_criada = self.company_service.resolve_or_create_in_transaction(
                    raw_cnpj=cnpj_norm,
                    razao_social=command.razao_social,
                    ramo_atividade=command.ramo_atividade,
                )

                # Estratégia especializada com acesso à empresa já resolvida na transação (ex.: SB09)
                strategy = self._get_strategy(command.setor.codigo)
                enriched_values = strategy.validate_and_enrich(
                    SectorStrategyContext(
                        setor=command.setor,
                        empresa=empresa,
                        data_atendimento=data_atend,
                        desfecho=desfecho,
                        values=validated_values,
                    )
                )
                enriched_values = self.enrich_in_transaction(
                    command=command,
                    empresa=empresa,
                    values=enriched_values,
                )

                # 11. Registrar atendimento (setor e colaborador sempre do backend - RN23)
                atendimento = Atendimento.objects.create(
                    data_atendimento=data_atend,
                    colaborador=command.user,
                    setor=command.setor,
                    empresa=empresa,
                    desfecho=desfecho,
                    chave_idempotencia=clean_idem,
                )

                # 12. Registrar valores tipados dos campos específicos
                self._persist_specific_values(
                    atendimento=atendimento,
                    campos_config=campos_config,
                    values=enriched_values,
                )

                # 13. Persistir auditoria obrigatória dentro da transação (sem vazar payload PROCON)
                self._persist_audit(
                    command=command,
                    atendimento=atendimento,
                    empresa=empresa,
                    empresa_criada=empresa_criada,
                    correlation_id=correlation_id,
                )

                # 15. Agendar evento pós-commit (Observer)
                self.event_bus.publish_after_commit(
                    AttendanceRegistered(
                        atendimento_id=atendimento.pk,
                        setor_codigo=command.setor.codigo,
                        data_atendimento=atendimento.data_atendimento,
                        correlation_id=correlation_id,
                    )
                )
        except IntegrityError as exc:
            if clean_idem:
                existing_idem = (
                    Atendimento.objects.select_related("empresa", "setor", "colaborador")
                    .filter(chave_idempotencia=clean_idem)
                    .first()
                )
                if existing_idem is not None:
                    return self._build_existing_result(existing_idem, command.user)
            raise ValidationError({"erro": "Conflito de integridade ao registrar atendimento."}) from exc

        warning = self.history_service.build_previous_warning(user=command.user, empresa=empresa)
        return AttendanceResult(
            atendimento=atendimento,
            empresa=empresa,
            empresa_criada=empresa_criada,
            valores_registrados=enriched_values,
            aviso_outros_setores=warning,
        )

    def _validate_actor_and_authorization(self, command: AttendanceCommand) -> None:
        user = command.user
        if not user or not getattr(user, "is_authenticated", False) or not user.ativo:
            raise PermissionDenied("Usuário não autenticado ou inativo.")
        if user.primeiro_acesso:
            raise PermissionDenied("Conclua o primeiro acesso antes de registrar atendimentos.")

    def _validate_sector(self, setor: Sector) -> None:
        if not setor or not setor.ativo:
            raise ValidationError({"setor": "Setor inválido ou inativo."})
        if self.expected_sector_code and setor.codigo != self.expected_sector_code:
            raise ValidationError(
                {"setor": f"Processador incompatível com o setor {setor.codigo}."}
            )

    def _validate_common_core(self, command: AttendanceCommand) -> tuple[date, str]:
        errors: dict[str, list[str]] = {}
        raw_date = command.data_atendimento
        parsed_date: date | None = None
        if isinstance(raw_date, date):
            parsed_date = raw_date
        elif isinstance(raw_date, str) and raw_date.strip():
            try:
                parsed_date = date.fromisoformat(raw_date.strip())
            except ValueError:
                errors["data_atendimento"] = ["Informe a data do atendimento no formato AAAA-MM-DD."]
        else:
            errors["data_atendimento"] = ["A data do atendimento é obrigatória."]

        if parsed_date is not None and parsed_date > timezone.localdate():
            errors["data_atendimento"] = ["A data do atendimento não pode estar no futuro (RN09)."]

        desfecho = str(command.desfecho or "").strip()
        if not desfecho or desfecho not in OFFICIAL_DESFECHOS:
            errors["desfecho"] = [
                f"Selecione um desfecho oficial válido: {', '.join(OFFICIAL_DESFECHOS)}."
            ]

        if errors:
            raise ValidationError({"campos": errors})
        assert parsed_date is not None
        return parsed_date, desfecho

    @staticmethod
    def _validate_cnpj(raw_cnpj: str | None) -> str:
        try:
            return validate_cnpj(raw_cnpj)
        except DjangoValidationError as exc:
            raise ValidationError({"empresa": {"cnpj": exc.messages}}) from exc

    @staticmethod
    def _load_sector_fields(setor: Sector) -> list[CampoSetor]:
        return list(
            CampoSetor.objects.filter(setor=setor, ativo=True)
            .exclude(codigo__in=["PT08", "PT09", "PT12"])
            .order_by("ordem", "codigo")
        )

    def _get_strategy(self, setor_codigo: str) -> SectorValidationStrategy:
        return self._validation_strategy or get_sector_validation_strategy(setor_codigo)

    def before_transaction(
        self,
        command: AttendanceCommand,
        values: dict[str, Any],
    ) -> dict[str, Any]:
        """Hook opcional para subclasses especializarem validações antes da transação."""
        return values

    def enrich_in_transaction(
        self,
        *,
        command: AttendanceCommand,
        empresa: Empresa,
        values: dict[str, Any],
    ) -> dict[str, Any]:
        """Hook opcional para subclasses enriquecerem valores dentro da transação."""
        return values

    @staticmethod
    def _persist_specific_values(
        *,
        atendimento: Atendimento,
        campos_config: list[CampoSetor],
        values: dict[str, Any],
    ) -> None:
        config_by_code = {c.codigo: c for c in campos_config}
        for code, val in values.items():
            if val is None or val == "":
                continue
            cfg = config_by_code.get(code)
            if cfg is None:
                continue
            kwargs: dict[str, Any] = {"atendimento": atendimento, "campo": cfg}
            tipo = cfg.tipo_dado
            if tipo in {TipoDadoCampo.TEXTO, TipoDadoCampo.ENUMERACAO}:
                kwargs["valor_texto"] = str(val)
            elif tipo == TipoDadoCampo.INTEIRO:
                kwargs["valor_inteiro"] = int(val)
            elif tipo in {TipoDadoCampo.DECIMAL, TipoDadoCampo.MONETARIO}:
                kwargs["valor_decimal"] = val
            elif tipo == TipoDadoCampo.DATA:
                kwargs["valor_data"] = val
            elif tipo == TipoDadoCampo.BOOLEANO:
                kwargs["valor_booleano"] = bool(val)
            elif tipo == TipoDadoCampo.REFERENCIA_DOMINIO:
                if not isinstance(val, OcupacaoCBO):
                    raise ValidationError({"campos": {code: ["Ocupação CBO inválida."]}})
                kwargs["valor_cbo"] = val
            ValorCampoAtendimento.objects.create(**kwargs)

    def _persist_audit(
        self,
        *,
        command: AttendanceCommand,
        atendimento: Atendimento,
        empresa: Empresa,
        empresa_criada: bool,
        correlation_id: str,
    ) -> None:
        self.audit_logger.log_event(
            tipo_operacao="REGISTRO_ATENDIMENTO",
            status="SUCESSO",
            usuario_responsavel=command.user,
            matricula_referencia=command.user.matricula,
            ip_origem=command.ip_origem,
            correlation_id=uuid.UUID(correlation_id),
            metadados={
                "atendimento_id": atendimento.pk,
                "setor": command.setor.codigo,
                "empresa_id": empresa.pk,
                "empresa_criada": empresa_criada,
                "cnpj_ref": format_cnpj(empresa.cnpj),
            },
        )

    def _build_existing_result(self, atendimento: Atendimento, user: Users) -> AttendanceResult:
        valores: dict[str, Any] = {}
        for row in atendimento.valores_campos.select_related("campo", "valor_cbo").all():
            valores[row.campo.codigo] = row.valor_nativo
        warning = self.history_service.build_previous_warning(user=user, empresa=atendimento.empresa)
        return AttendanceResult(
            atendimento=atendimento,
            empresa=atendimento.empresa,
            empresa_criada=False,
            valores_registrados=valores,
            aviso_outros_setores=warning,
            reused_idempotent=True,
        )
