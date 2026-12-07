from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from users.models import NivelAcesso
from .cnpj import format_cnpj, normalize_cnpj, validate_cnpj
from .domain.catalog_definitions import INDICATOR_FORMULA_DESCRIPTIONS
from .models import (
    Atendimento,
    CampoSetor,
    CodigoSetor,
    ConfiguracaoIndicadorSetor,
    Empresa,
    Indicador,
    OcupacaoCBO,
    Sector,
)


class SectorSerializer(serializers.ModelSerializer):
    class Meta:
        model = Sector
        fields = [
            "id_setor",
            "codigo",
            "nome",
            "ativo",
            "escopo_reduzido",
            "possui_indicadores_proprios",
            "participa_fomento_cruzado",
            "requer_sigilo_cnpj",
        ]
        read_only_fields = fields


class OcupacaoCBOSerializer(serializers.ModelSerializer):
    class Meta:
        model = OcupacaoCBO
        fields = ["id_ocupacao", "codigo", "titulo", "familia", "ativo"]
        read_only_fields = fields


class CampoSetorSerializer(serializers.ModelSerializer):
    codigo_setor = serializers.CharField(source="setor.codigo", read_only=True)

    class Meta:
        model = CampoSetor
        fields = [
            "id_campo",
            "setor",
            "codigo_setor",
            "codigo",
            "nome",
            "descricao",
            "tipo_dado",
            "obrigatorio",
            "automatico",
            "condicao_obrigatoria",
            "validacao",
            "dominio_valores",
            "ordem",
            "ativo",
        ]
        read_only_fields = fields


class IndicadorSerializer(serializers.ModelSerializer):
    codigo_setor = serializers.CharField(source="id_setor.codigo", read_only=True)
    tipo_grafico = serializers.CharField(read_only=True)
    formula_descricao = serializers.SerializerMethodField()

    def get_formula_descricao(self, obj):
        return INDICATOR_FORMULA_DESCRIPTIONS.get(obj.codigo, obj.formula_descricao)

    class Meta:
        model = Indicador
        fields = [
            "id_indicador",
            "codigo",
            "nome",
            "id_setor",
            "codigo_setor",
            "escopo",
            "tipo_dado",
            "tipo_grafico",
            "unidade",
            "formula_descricao",
            "view_origem",
            "view_implementada",
            "ativo",
        ]
        read_only_fields = fields


class ConfiguracaoIndicadorSetorSerializer(serializers.ModelSerializer):
    codigo_indicador = serializers.CharField(source="indicador.codigo", read_only=True)
    nome_indicador = serializers.CharField(source="indicador.nome", read_only=True)

    class Meta:
        model = ConfiguracaoIndicadorSetor
        fields = [
            "id_configuracao",
            "setor",
            "indicador",
            "codigo_indicador",
            "nome_indicador",
            "exibir",
            "ordem",
            "atualizado_por",
            "atualizado_em",
        ]
        read_only_fields = ["id_configuracao", "atualizado_por", "atualizado_em"]


class EmpresaSerializer(serializers.ModelSerializer):
    setores_atendidos = serializers.SerializerMethodField()
    cnpj_formatado = serializers.SerializerMethodField()

    class Meta:
        model = Empresa
        fields = ["id", "cnpj", "cnpj_formatado", "razao_social", "ramo_atividade", "setores_atendidos"]

    def get_cnpj_formatado(self, obj):
        return format_cnpj(obj.cnpj)

    def get_setores_atendidos(self, obj):
        request = self.context.get("request")
        user = getattr(request, "user", None)
        pode_ver_procon = bool(
            user
            and getattr(user, "is_authenticated", False)
            and (
                user.nivel_acesso == NivelAcesso.SECRETARIO
                or getattr(getattr(user, "id_setor", None), "codigo", None) == CodigoSetor.PROCON
            )
        )
        qs = obj.atendimentos.all()
        if not pode_ver_procon:
            qs = qs.exclude(setor__codigo=CodigoSetor.PROCON)
        return sorted(set(qs.values_list("setor__nome", flat=True)))

    def validate_cnpj(self, value):
        normalized = normalize_cnpj(value)
        try:
            validate_cnpj(normalized)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(exc.messages) from exc
        qs = Empresa.objects.filter(cnpj=normalized)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Esta empresa já está cadastrada.")
        return normalized


class AtendimentoSerializer(serializers.ModelSerializer):
    colaborador = serializers.PrimaryKeyRelatedField(read_only=True)

    class Meta:
        model = Atendimento
        fields = [
            "id",
            "empresa",
            "setor",
            "colaborador",
            "data_atendimento",
            "desfecho",
            "criado_em",
        ]
        read_only_fields = ["id", "colaborador", "criado_em"]
        extra_kwargs = {"setor": {"required": False}}

    def validate(self, attrs):
        user = self.context["request"].user
        if user.nivel_acesso != NivelAcesso.SECRETARIO:
            if not user.id_setor_id:
                raise serializers.ValidationError("Seu usuário precisa estar vinculado a um setor.")
            attrs["setor"] = user.id_setor
        elif not (attrs.get("setor") or getattr(self.instance, "setor_id", None)):
            raise serializers.ValidationError({"setor": "Informe o setor."})
        if self.instance:
            for field in ("empresa", "setor"):
                old = getattr(self.instance, f"{field}_id")
                new = attrs.get(field)
                if new is not None and new.pk != old:
                    raise serializers.ValidationError({field: "Este vínculo não pode ser alterado."})
        return attrs
