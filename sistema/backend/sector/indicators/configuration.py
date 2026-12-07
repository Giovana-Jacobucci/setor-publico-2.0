"""Serviço de configuração dos indicadores exibidos por setor (RF11, RF12)."""

from __future__ import annotations

from typing import Any

from django.db import transaction
from rest_framework.exceptions import PermissionDenied, ValidationError

from sector.events import DomainEventBus, get_default_event_bus
from sector.models import ConfiguracaoIndicadorSetor, Indicador, Sector
from users.models import NivelAcesso, Users


class IndicatorConfigurationService:
    """Permite ao Secretário (qualquer setor) e Gestor (próprio setor) configurar o painel."""

    def __init__(self, *, event_bus: DomainEventBus | None = None) -> None:
        self.event_bus = event_bus or get_default_event_bus()

    def resolve_sector_for_config(self, *, user: Users, requested_sector_code: str | None) -> Sector:
        if user.nivel_acesso == NivelAcesso.SECRETARIO:
            code = (requested_sector_code or "").strip().upper()
            if not code and user.id_setor_id:
                code = user.id_setor.codigo
            if not code:
                sector = Sector.objects.filter(ativo=True, possui_indicadores_proprios=True).order_by("codigo").first()
            else:
                sector = Sector.objects.filter(codigo=code, ativo=True).first()
            if sector is None:
                raise ValidationError({"setor": "Setor inválido ou inativo."})
            if not sector.possui_indicadores_proprios:
                raise ValidationError({"setor": f"O setor {sector.nome} não possui indicadores setoriais próprios."})
            return sector

        if not user.id_setor_id or not user.id_setor.ativo:
            raise PermissionDenied("Seu usuário não possui setor ativo vinculado.")
        if requested_sector_code and requested_sector_code.strip().upper() != user.id_setor.codigo:
            raise PermissionDenied("Não é permitido consultar ou configurar indicadores de outro setor.")
        if not user.id_setor.possui_indicadores_proprios:
            raise ValidationError({"setor": f"O setor {user.id_setor.nome} não possui indicadores setoriais próprios."})
        return user.id_setor

    def get_configuration(self, *, user: Users, requested_sector_code: str | None = None) -> list[dict[str, Any]]:
        sector = self.resolve_sector_for_config(user=user, requested_sector_code=requested_sector_code)
        configs = (
            ConfiguracaoIndicadorSetor.objects.filter(
                setor=sector,
                indicador__id_setor=sector,
                indicador__ativo=True,
            )
            .select_related("indicador", "setor")
            .order_by("ordem", "indicador__codigo")
        )
        return [
            {
                "id_configuracao": cfg.id_configuracao,
                "setor": cfg.setor.codigo,
                "codigo": cfg.indicador.codigo,
                "nome": cfg.indicador.nome,
                "tipo_dado": cfg.indicador.tipo_dado,
                "unidade": cfg.indicador.unidade,
                "exibir": cfg.exibir,
                "ordem": cfg.ordem,
            }
            for cfg in configs
        ]

    @transaction.atomic
    def update_configuration(
        self,
        *,
        user: Users,
        requested_sector_code: str | None,
        items: list[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        if user.nivel_acesso not in {NivelAcesso.SECRETARIO, NivelAcesso.GESTOR}:
            raise PermissionDenied("Apenas Secretário ou Gestor podem alterar a configuração do painel.")

        sector = self.resolve_sector_for_config(user=user, requested_sector_code=requested_sector_code)
        if not isinstance(items, list) or not items:
            raise ValidationError({"indicadores": "Informe a lista de configurações de indicadores."})

        allowed_indicators = {
            ind.codigo: ind
            for ind in Indicador.objects.filter(id_setor=sector, ativo=True)
        }
        seen_codes: set[str] = set()
        for idx, item in enumerate(items, start=1):
            if not isinstance(item, dict):
                raise ValidationError({"indicadores": "Cada item da configuração deve ser um objeto JSON."})
            code = str(item.get("codigo") or "").strip().upper()
            if code in seen_codes:
                raise ValidationError({"indicadores": f"Indicador duplicado na configuração: {code}."})
            seen_codes.add(code)

            ind = allowed_indicators.get(code)
            if ind is None:
                raise ValidationError(
                    {"indicadores": f"O indicador '{code}' não existe ou não pertence ao setor {sector.codigo}."}
                )

            exibir = item.get("exibir")
            if not isinstance(exibir, bool):
                raise ValidationError({"indicadores": f"O campo 'exibir' de {code} deve ser booleano."})
            ordem = item.get("ordem", idx)
            if isinstance(ordem, bool) or not isinstance(ordem, int) or ordem < 1:
                raise ValidationError({"indicadores": f"A ordem de {code} deve ser inteiro positivo."})

            ConfiguracaoIndicadorSetor.objects.update_or_create(
                setor=sector,
                indicador=ind,
                defaults={
                    "exibir": exibir,
                    "ordem": ordem,
                    "atualizado_por": user,
                },
            )

        return self.get_configuration(user=user, requested_sector_code=sector.codigo)
