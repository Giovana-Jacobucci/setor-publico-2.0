"""Validador central de campos específicos configurados no PostgreSQL (RF39)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal, InvalidOperation
import re
from typing import Any

from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from sector.models import CampoSetor, OcupacaoCBO, Sector, TipoDadoCampo

from .composite import AllOfRule, ConditionalRule
from .condition_evaluator import build_validation_rule_from_spec, evaluate_condition_spec
from .contracts import ValidationContext, ValidationResult
from .rules import AllowedValuesRule, RequiredFieldRule


_INT_STR_RE = re.compile(r"^[+-]?\d+$")


class DynamicFieldValidator:
    """Coage tipos, valida domínios/regras Composite e impede manipulação de campos."""

    def validate(
        self,
        *,
        setor: Sector,
        data_atendimento: date,
        desfecho: str,
        raw_campos: Any,
        campos_config: list[CampoSetor] | None = None,
    ) -> tuple[dict[str, Any], list[CampoSetor]]:
        if raw_campos is None:
            raw_campos = {}
        if not isinstance(raw_campos, dict):
            raise ValidationError({"campos_especificos": "Informe um objeto JSON válido para os campos específicos."})

        configs = (
            list(campos_config)
            if campos_config is not None
            else list(CampoSetor.objects.filter(setor=setor, ativo=True).order_by("ordem", "codigo"))
        )
        config_by_code = {c.codigo: c for c in configs}

        errors: dict[str, list[str]] = {}
        normalized_values: dict[str, Any] = {}

        # 1. Rejeita campos desconhecidos, de outro setor, inativos ou automáticos manipulados
        for raw_key, raw_val in raw_campos.items():
            code = str(raw_key or "").strip().upper()
            cfg = config_by_code.get(code)
            if cfg is None:
                errors.setdefault(code or "campo", []).append(
                    f"O campo '{raw_key}' não pertence aos campos ativos do setor {setor.codigo}."
                )
                continue
            if cfg.automatico:
                if raw_val is not None and raw_val != "":
                    errors.setdefault(code, []).append(
                        f"O campo '{cfg.nome}' ({code}) é calculado automaticamente e não pode ser informado manualmente."
                    )
                continue

            coerced, type_error = self._coerce_value(cfg, raw_val)
            if type_error:
                errors.setdefault(code, []).append(type_error)
            elif coerced is not None:
                normalized_values[code] = coerced

        if errors:
            raise ValidationError({"campos": errors})

        # 2. Monta árvore Composite de validação para todos os campos configurados
        context = ValidationContext(
            setor_codigo=setor.codigo,
            data_atendimento=data_atendimento,
            desfecho=desfecho,
            values=normalized_values,
            today=timezone.localdate(),
        )

        rules = []
        for cfg in configs:
            if cfg.automatico:
                continue
            if cfg.obrigatorio:
                rules.append(RequiredFieldRule(cfg.codigo, cfg.nome))
            elif cfg.condicao_obrigatoria is not None:
                try:
                    spec = cfg.condicao_obrigatoria
                    rules.append(
                        ConditionalRule(
                            predicate=lambda ctx, s=spec: evaluate_condition_spec(s, ctx),
                            inner_rule=RequiredFieldRule(cfg.codigo, cfg.nome),
                        )
                    )
                except DjangoValidationError as exc:
                    raise ValidationError(
                        {"configuracao": f"Configuração inválida no campo {cfg.codigo}: {exc.messages[0]}"}
                    ) from exc

            if cfg.tipo_dado == TipoDadoCampo.ENUMERACAO and isinstance(cfg.dominio_valores, list):
                rules.append(AllowedValuesRule(cfg.codigo, cfg.nome, cfg.dominio_valores))

            if cfg.validacao is not None:
                try:
                    spec_rule = build_validation_rule_from_spec(
                        cfg.validacao,
                        field_code=cfg.codigo,
                        field_name=cfg.nome,
                    )
                    if spec_rule is not None:
                        rules.append(spec_rule)
                except DjangoValidationError as exc:
                    raise ValidationError(
                        {"configuracao": f"Regra de validação inválida no campo {cfg.codigo}: {exc.messages[0]}"}
                    ) from exc

        result: ValidationResult = AllOfRule(rules).validate(context)
        if not result.valid:
            raise ValidationError({"campos": result.errors})

        return normalized_values, configs

    def _coerce_value(self, cfg: CampoSetor, raw_val: Any) -> tuple[Any, str | None]:
        """Converte valor respeitando estritamente cada tipo suportado, sem transformar ausência em False/0."""
        if raw_val is None or raw_val == "":
            return None, None

        tipo = cfg.tipo_dado
        if tipo in {TipoDadoCampo.TEXTO, TipoDadoCampo.ENUMERACAO}:
            if isinstance(raw_val, (dict, list, bool)):
                return None, f"'{cfg.nome}' exige um valor textual válido."
            text = str(raw_val).strip()
            return (text or None), None

        if tipo == TipoDadoCampo.INTEIRO:
            if isinstance(raw_val, bool):
                return None, f"'{cfg.nome}' exige um número inteiro (não booleano)."
            if isinstance(raw_val, float):
                return None, f"'{cfg.nome}' não aceita casas decimais."
            if isinstance(raw_val, int):
                return raw_val, None
            text = str(raw_val).strip()
            if not _INT_STR_RE.fullmatch(text):
                return None, f"'{cfg.nome}' exige um número inteiro válido."
            return int(text), None

        if tipo in {TipoDadoCampo.DECIMAL, TipoDadoCampo.MONETARIO}:
            if isinstance(raw_val, bool):
                return None, f"'{cfg.nome}' exige um valor numérico válido."
            try:
                dec = self._parse_decimal(raw_val)
            except (InvalidOperation, ValueError):
                return None, f"'{cfg.nome}' exige um número decimal válido."
            if abs(dec.as_tuple().exponent) > 2:
                return None, f"'{cfg.nome}' aceita no máximo 2 casas decimais."
            return dec.quantize(Decimal("0.01")), None

        if tipo == TipoDadoCampo.DATA:
            if isinstance(raw_val, date):
                return raw_val, None
            text = str(raw_val).strip()
            try:
                return date.fromisoformat(text), None
            except ValueError:
                return None, f"'{cfg.nome}' exige uma data válida no formato AAAA-MM-DD."

        if tipo == TipoDadoCampo.BOOLEANO:
            if isinstance(raw_val, bool):
                return raw_val, None
            if isinstance(raw_val, str):
                norm = raw_val.strip().lower()
                if norm in {"true", "1", "sim", "s"}:
                    return True, None
                if norm in {"false", "0", "nao", "não", "n"}:
                    return False, None
            return None, f"'{cfg.nome}' exige um valor booleano (Sim/Não)."

        if tipo == TipoDadoCampo.REFERENCIA_DOMINIO:
            cbo = None
            if isinstance(raw_val, OcupacaoCBO):
                cbo = raw_val if raw_val.ativo else None
            elif isinstance(raw_val, int) and not isinstance(raw_val, bool):
                cbo = OcupacaoCBO.objects.filter(pk=raw_val, ativo=True).first()
            else:
                text = str(raw_val).strip()
                if text.isdigit():
                    cbo = OcupacaoCBO.objects.filter(pk=int(text), ativo=True).first()
                if cbo is None:
                    cbo = OcupacaoCBO.objects.filter(codigo__iexact=text, ativo=True).first()
            if cbo is None:
                return None, f"'{cfg.nome}' exige uma ocupação CBO oficial ativa."
            return cbo, None

        return None, f"Tipo de dado não suportado: {tipo}."  # pragma: no cover

    @staticmethod
    def _parse_decimal(raw_val: Any) -> Decimal:
        if isinstance(raw_val, Decimal):
            return raw_val
        if isinstance(raw_val, int):
            return Decimal(raw_val)
        if isinstance(raw_val, float):
            return Decimal(str(raw_val))
        text = str(raw_val).strip()
        text = text.replace("R$", "").replace(" ", "")
        # Formato brasileiro "1.234,56" ou "1234,56"
        if "," in text:
            text = text.replace(".", "").replace(",", ".")
        return Decimal(text)
