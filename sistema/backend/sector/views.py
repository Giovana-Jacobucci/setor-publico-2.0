from rest_framework import generics, status
from rest_framework.exceptions import NotFound
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from users.models import NivelAcesso
from users.permissions import IsFirstAccessCompleted
from users.policies import get_authorized_sectors
from users.services.audit_service import extract_client_ip

from .cnpj import format_cnpj
from .indicators import IndicatorConfigurationService, IndicatorFacade
from .models import CampoSetor, Empresa, Indicador, OcupacaoCBO, Sector
from .serializers import (
    CampoSetorSerializer,
    EmpresaSerializer,
    IndicadorSerializer,
    OcupacaoCBOSerializer,
    SectorSerializer,
)
from .services import (
    AttendanceService,
    CompanyHistoryService,
    CompanyService,
    FieldConfigurationService,
)


class SectorListView(generics.ListAPIView):
    """Consulta somente-leitura dos setores autorizados ao perfil autenticado."""

    serializer_class = SectorSerializer
    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]
    pagination_class = None

    def get_queryset(self):
        return get_authorized_sectors(self.request.user)


class SectorDetailView(generics.RetrieveAPIView):
    serializer_class = SectorSerializer
    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def get_queryset(self):
        return get_authorized_sectors(self.request.user)


class OcupacaoCBOListView(generics.ListAPIView):
    queryset = OcupacaoCBO.objects.filter(ativo=True).order_by("titulo")
    serializer_class = OcupacaoCBOSerializer
    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]


class CampoSetorListView(generics.ListAPIView):
    """Consulta somente-leitura dos campos específicos configurados por setor (RF39)."""

    serializer_class = CampoSetorSerializer
    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def get_queryset(self):
        user = self.request.user
        qs = CampoSetor.objects.filter(ativo=True).select_related("setor").order_by("setor__codigo", "ordem")
        if user.nivel_acesso == NivelAcesso.SECRETARIO:
            codigo = self.request.query_params.get("setor")
            return qs.filter(setor__codigo=codigo.upper()) if codigo else qs
        if not user.id_setor_id:
            return CampoSetor.objects.none()
        return qs.filter(setor_id=user.id_setor_id)


class IndicadorCatalogListView(generics.ListAPIView):
    """Catálogo oficial somente-leitura de indicadores (RF13, RN07, RN24 — sem lançamentos manuais)."""

    serializer_class = IndicadorSerializer
    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def get_queryset(self):
        user = self.request.user
        qs = Indicador.objects.filter(ativo=True).select_related("id_setor").order_by("codigo")
        if user.nivel_acesso == NivelAcesso.SECRETARIO:
            codigo = (self.request.query_params.get("setor") or "").strip().upper()
            return qs.filter(id_setor__codigo=codigo) if codigo else qs
        if not user.id_setor_id or not getattr(user.id_setor, "possui_indicadores_proprios", False):
            return Indicador.objects.none()
        return qs.filter(id_setor_id=user.id_setor_id)


class EmpresaListView(generics.ListAPIView):
    """Listagem somente-leitura de empresas autorizadas ao escopo do usuário (sem CRUD irrestrito)."""

    serializer_class = EmpresaSerializer
    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def get_queryset(self):
        return CompanyService().list_authorized_companies(
            user=self.request.user,
            cnpj_filter=self.request.query_params.get("cnpj"),
            search=self.request.query_params.get("search"),
        )


class CompanyLookupView(APIView):
    """Consulta síncrona de Empresa por CNPJ com aviso e histórico compartilhado seguro (RF30, RF31, RF41)."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def get(self, request):
        cnpj = request.query_params.get("cnpj")
        data = CompanyService().lookup_by_cnpj(user=request.user, raw_cnpj=cnpj)
        return Response(data, status=status.HTTP_200_OK)


class EmpresaHistoryView(APIView):
    """Linha do tempo paginada de atendimentos compartilháveis de uma empresa (RF41, RNF17)."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def get(self, request, pk: int):
        empresa = Empresa.objects.filter(pk=pk).first()
        if empresa is None:
            raise NotFound("Empresa não encontrada.")

        history_service = CompanyHistoryService()
        qs = history_service.get_authorized_queryset(user=request.user, empresa=empresa)

        # Impede deduzir existência de empresa que possua apenas reclamações protegidas do PROCON
        if request.user.nivel_acesso != NivelAcesso.SECRETARIO:
            if not qs.exists() and not empresa.atendimentos.filter(setor_id=request.user.id_setor_id).exists():
                return Response(
                    {
                        "empresa": {
                            "id": empresa.pk,
                            "cnpj": empresa.cnpj,
                            "cnpj_formatado": format_cnpj(empresa.cnpj),
                            "razao_social": empresa.razao_social,
                            "ramo_atividade": empresa.ramo_atividade,
                        },
                        "count": 0,
                        "next": None,
                        "previous": None,
                        "results": [],
                    },
                    status=status.HTTP_200_OK,
                )

        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        items = history_service.serialize_history_items(
            user=request.user,
            atendimentos=list(page or []),
        )
        return paginator.get_paginated_response(items)


class AttendanceConfigView(APIView):
    """Entrega o contrato completo do formulário dinâmico único para o setor do usuário (RF39)."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def get(self, request):
        requested_sector = request.query_params.get("setor")
        config = FieldConfigurationService().get_dynamic_form_configuration(
            user=request.user,
            requested_sector_code=requested_sector,
        )
        return Response(config, status=status.HTTP_200_OK)


class AttendanceListCreateView(APIView):
    """Listagem segregada e registro transacional de atendimentos (RF10, RF37, RF38, RF39)."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def get(self, request):
        service = AttendanceService()
        qs = service.list_authorized_attendances(
            user=request.user,
            setor_codigo=request.query_params.get("setor"),
            data_inicio=request.query_params.get("data_inicio"),
            data_fim=request.query_params.get("data_fim"),
            cnpj=request.query_params.get("cnpj"),
        )
        paginator = PageNumberPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        items = [service.serialize_attendance_detail(item) for item in (page or [])]
        return paginator.get_paginated_response(items)

    def post(self, request):
        service = AttendanceService()
        idem_key = request.headers.get("Idempotency-Key")
        result = service.register_attendance(
            user=request.user,
            payload=request.data,
            idempotency_key=idem_key,
            ip_origem=extract_client_ip(request),
        )
        response_data = {
            "status": "reutilizado_idempotente" if result.reused_idempotent else "registrado",
            "empresa_criada": result.empresa_criada,
            "aviso_outros_setores": result.aviso_outros_setores,
            "atendimento": service.serialize_attendance_detail(result.atendimento),
        }
        code = status.HTTP_200_OK if result.reused_idempotent else status.HTTP_201_CREATED
        return Response(response_data, status=code)


class AttendanceDetailView(APIView):
    """Consulta e atualização restrita (desfecho e vagas preenchidas no PAT) de atendimento."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def get(self, request, pk: int):
        service = AttendanceService()
        atendimento = (
            service.list_authorized_attendances(user=request.user)
            .filter(pk=pk)
            .first()
        )
        if atendimento is None:
            raise NotFound("Atendimento não encontrado ou não autorizado para o seu perfil/setor.")
        return Response(service.serialize_attendance_detail(atendimento), status=status.HTTP_200_OK)

    def patch(self, request, pk: int):
        service = AttendanceService()
        atendimento = service.update_attendance(
            user=request.user,
            atendimento_id=pk,
            payload=request.data,
        )
        return Response(
            {"atendimento": service.serialize_attendance_detail(atendimento)},
            status=status.HTTP_200_OK,
        )


class IndicatorListView(APIView):
    """Indicadores setoriais calculados pelas Views PostgreSQL (RF14, RF21-RF24, RF40)."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def get(self, request):
        apenas_cfg = str(request.query_params.get("apenas_configurados") or "").lower() in {"1", "true", "sim"}
        data = IndicatorFacade().get_sector_indicators(
            user=request.user,
            setor_codigo=request.query_params.get("setor"),
            data_inicio=request.query_params.get("data_inicio"),
            data_fim=request.query_params.get("data_fim"),
            apenas_configurados=apenas_cfg,
        )
        return Response(data, status=status.HTTP_200_OK)


class IndicatorConfigView(APIView):
    """Consulta e atualização da configuração de exibição de indicadores por setor (RF11, RF12)."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def get(self, request):
        data = IndicatorConfigurationService().get_configuration(
            user=request.user,
            requested_sector_code=request.query_params.get("setor"),
        )
        return Response({"configuracoes": data}, status=status.HTTP_200_OK)

    def put(self, request):
        setor_param = request.query_params.get("setor") or (
            request.data.get("setor") if isinstance(request.data, dict) else None
        )
        items = request.data.get("indicadores") if isinstance(request.data, dict) else request.data
        data = IndicatorConfigurationService().update_configuration(
            user=request.user,
            requested_sector_code=setor_param,
            items=items,
        )
        return Response({"configuracoes": data}, status=status.HTTP_200_OK)


class IndicatorDetailView(APIView):
    """Consulta individual padronizada de indicador setorial ou cruzado autorizado."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def get(self, request, codigo: str):
        data = IndicatorFacade().get_indicator(
            user=request.user,
            codigo=codigo,
            data_inicio=request.query_params.get("data_inicio"),
            data_fim=request.query_params.get("data_fim"),
        )
        return Response(data, status=status.HTTP_200_OK)


class IndicatorEvolutionView(APIView):
    """Série temporal mensal/anual com recomputação determinística (RF27)."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def get(self, request, codigo: str):
        data = IndicatorFacade().get_evolution(
            user=request.user,
            codigo=codigo,
            data_inicio=request.query_params.get("data_inicio"),
            data_fim=request.query_params.get("data_fim"),
            granularidade=request.query_params.get("granularidade", "mensal"),
        )
        return Response(data, status=status.HTTP_200_OK)


class IndicatorComparisonView(APIView):
    """Comparação determinística entre dois períodos (Período A vs. Período B)."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def _handle(self, request, codigo: str):
        src = request.data if request.method == "POST" and isinstance(request.data, dict) else request.query_params
        data = IndicatorFacade().compare_periods(
            user=request.user,
            codigo=codigo,
            inicio_a=src.get("inicio_a"),
            fim_a=src.get("fim_a"),
            inicio_b=src.get("inicio_b"),
            fim_b=src.get("fim_b"),
        )
        return Response(data, status=status.HTTP_200_OK)

    def get(self, request, codigo: str):
        return self._handle(request, codigo)

    def post(self, request, codigo: str):
        return self._handle(request, codigo)


class CrossIndicatorListView(APIView):
    """Indicadores cruzados de fomento IC-01 a IC-04 (Secretário e Gestor; exclui PROCON)."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def get(self, request):
        data = IndicatorFacade().get_cross_indicators(
            user=request.user,
            data_inicio=request.query_params.get("data_inicio"),
            data_fim=request.query_params.get("data_fim"),
        )
        return Response(data, status=status.HTTP_200_OK)


class CrossIndicatorDetailView(APIView):
    """Consulta individual de indicador cruzado (IC-01 a IC-04)."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def get(self, request, codigo: str):
        data = IndicatorFacade().get_indicator(
            user=request.user,
            codigo=codigo,
            data_inicio=request.query_params.get("data_inicio"),
            data_fim=request.query_params.get("data_fim"),
        )
        return Response(data, status=status.HTTP_200_OK)


class CrossIndicatorTrailView(APIView):
    """Detalhamento autorizado das trilhas multissetoriais de fomento (RF34)."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def get(self, request, codigo: str):
        data = IndicatorFacade().get_cross_trails(
            user=request.user,
            codigo=codigo,
            data_inicio=request.query_params.get("data_inicio"),
            data_fim=request.query_params.get("data_fim"),
        )
        return Response(data, status=status.HTTP_200_OK)


class IndicatorVersionView(APIView):
    """Retorna a versão operacional mais recente de atendimentos/configurações para polling leve (RF20)."""

    permission_classes = [IsAuthenticated, IsFirstAccessCompleted]

    def get(self, request):
        from django.db.models import Max
        from .models import Atendimento, ConfiguracaoIndicadorSetor

        last_atend = Atendimento.objects.aggregate(m=Max("id"))["m"] or 0
        last_cfg = ConfiguracaoIndicadorSetor.objects.aggregate(m=Max("atualizado_em"))["m"]
        version_token = f"{last_atend}:{last_cfg.isoformat() if last_cfg else '0'}"
        return Response({"versao_dados": version_token}, status=status.HTTP_200_OK)
