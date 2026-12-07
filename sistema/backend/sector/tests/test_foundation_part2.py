"""Bateria obrigatória de testes da Fundação e Modelagem em PostgreSQL real (Parte 2 — Seção 30)."""

from datetime import date, timedelta
from decimal import Decimal
from io import StringIO

from django.apps import apps
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.db import IntegrityError, connection, transaction
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.urls import resolve
from django.urls.exceptions import Resolver404
from django.utils import timezone

from sector.cnpj import cnpj_check_digits, validate_cnpj
from sector.domain.indicator_contracts import EscopoIndicador, TipoDadoIndicador, TipoGraficoIndicador
from sector.domain.validation_specs import (
    CompositeConditionSpec,
    LeafConditionSpec,
    parse_condition_spec,
    parse_validation_spec,
)
from sector.models import (
    Atendimento,
    AuditoriaConsultaIA,
    CampoSetor,
    CodigoSetor,
    ConfiguracaoIndicadorSetor,
    DesfechoAtendimento,
    Empresa,
    Indicador,
    OcupacaoCBO,
    RamoAtividade,
    Sector,
    TipoDadoCampo,
    ValorCampoAtendimento,
)
from users.models import NivelAcesso, Users


class FoundationDatabaseAndMigrationsTest(TestCase):
    """Verifica PostgreSQL real, integridade de migrations, tabelas criadas e ausência de módulos removidos."""

    def test_postgresql_real_backend_and_no_pending_migrations(self):
        self.assertEqual(connection.vendor, "postgresql")
        out = StringIO()
        call_command("makemigrations", "--check", "--dry-run", stdout=out)

    def test_expected_tables_exist_and_removed_tables_are_absent(self):
        tables = set(connection.introspection.table_names())
        expected = {
            "setores",
            "usuarios",
            "ocupacoes_cbo",
            "empresas",
            "atendimentos",
            "campos_setor",
            "valores_campos_atendimento",
            "indicadores",
            "configuracoes_indicadores_setor",
            "auditoria_consultas_ia",
        }
        self.assertTrue(expected.issubset(tables), f"Tabelas faltantes: {expected - tables}")

        removed_tables = {"atividades", "historico_senhas", "projetos", "tarefas", "oficios"}
        self.assertTrue(tables.isdisjoint(removed_tables), f"Tabelas legadas ativas: {tables & removed_tables}")

    def test_removed_apps_and_removed_fields_are_absent(self):
        installed_labels = {cfg.label for cfg in apps.get_app_configs()}
        self.assertNotIn("projects", installed_labels)
        self.assertNotIn("oficios", installed_labels)

        empresa_fields = {f.name for f in Empresa._meta.get_fields()}
        for forbidden in ("cep", "bairro", "numero", "endereco", "cpf", "localidade"):
            self.assertNotIn(forbidden, empresa_fields)

        atendimento_fields = {f.name for f in Atendimento._meta.get_fields()}
        for forbidden in ("cep", "bairro", "numero", "duracao", "duracao_minutos", "cpf"):
            self.assertNotIn(forbidden, atendimento_fields)

    def test_obsolete_routes_are_not_registered(self):
        obsolete_paths = [
            "/api/v1/projetos/",
            "/api/v1/tarefas/",
            "/api/v1/oficios/",
            "/api/v1/atividades/",
            "/api/v1/documentos/status/",
            "/api/v1/documentos/perguntar/",
            "/api/v1/analise-ia/perguntar/",
            "/api/v1/dashboard/perguntar/",
        ]
        for path in obsolete_paths:
            with self.subTest(path=path):
                with self.assertRaises(Resolver404):
                    resolve(path)


class SeedsAndCatalogFoundationTest(TestCase):
    """Valida criação e idempotência de setores, domínios, campos dinâmicos e catálogo de indicadores."""

    def test_seed_initial_is_idempotent_and_populates_official_structures(self):
        call_command("seed_initial", stdout=StringIO())
        counts_first = (
            Sector.objects.count(),
            OcupacaoCBO.objects.count(),
            CampoSetor.objects.count(),
            Indicador.objects.count(),
            ConfiguracaoIndicadorSetor.objects.count(),
        )
        call_command("seed_initial", stdout=StringIO())
        counts_second = (
            Sector.objects.count(),
            OcupacaoCBO.objects.count(),
            CampoSetor.objects.count(),
            Indicador.objects.count(),
            ConfiguracaoIndicadorSetor.objects.count(),
        )
        self.assertEqual(counts_first, counts_second)
        self.assertEqual(Sector.objects.filter(ativo=True).count(), 4)
        self.assertEqual(
            set(Sector.objects.values_list("codigo", flat=True)),
            {"BP", "PAT", "SEBRAE", "PROCON"},
        )

        # Campos configuráveis: 12 BP + 11 PAT + 8 SEBRAE + 1 PROCON = 32
        self.assertEqual(CampoSetor.objects.filter(ativo=True).count(), 32)
        procon = Sector.objects.get(codigo=CodigoSetor.PROCON)
        self.assertTrue(procon.escopo_reduzido)
        self.assertFalse(procon.possui_indicadores_proprios)
        self.assertFalse(procon.participa_fomento_cruzado)
        self.assertTrue(procon.requer_sigilo_cnpj)
        self.assertEqual(
            list(CampoSetor.objects.filter(setor=procon, ativo=True).values_list("codigo", flat=True)),
            ["PC01"],
        )

        # Catálogo: 9 BP + 9 PAT + 8 SEBRAE + 4 Cruzados = 30 (zero PROCON, zero IC-05..IC-12)
        self.assertEqual(Indicador.objects.filter(ativo=True).count(), 30)
        self.assertEqual(Indicador.objects.filter(id_setor=procon).count(), 0)
        self.assertEqual(
            set(Indicador.objects.filter(escopo=EscopoIndicador.CRUZADO).values_list("codigo", flat=True)),
            {"IC-01", "IC-02", "IC-03", "IC-04"},
        )
        self.assertTrue(all(not ind.view_implementada for ind in Indicador.objects.all()))

        # Mapeamento determinístico de gráficos (RN10–RN13)
        self.assertEqual(Indicador.objects.get(codigo="BP-I1").tipo_grafico, TipoGraficoIndicador.BARRAS)
        self.assertEqual(Indicador.objects.get(codigo="BP-I4").tipo_grafico, TipoGraficoIndicador.LINHA)
        self.assertEqual(Indicador.objects.get(codigo="SB-I4").tipo_grafico, TipoGraficoIndicador.LINHA)
        self.assertEqual(Indicador.objects.get(codigo="IC-01").tipo_grafico, TipoGraficoIndicador.DONUT)

        # Configuração inicial de apresentação: 26 indicadores setoriais (9 + 9 + 8), nenhum do PROCON
        self.assertEqual(ConfiguracaoIndicadorSetor.objects.count(), 26)
        self.assertEqual(ConfiguracaoIndicadorSetor.objects.filter(setor=procon).count(), 0)

    def test_procon_cannot_receive_sectoral_indicators(self):
        call_command("seed_setores", stdout=StringIO())
        procon = Sector.objects.get(codigo="PROCON")
        with self.assertRaises(ValidationError):
            Indicador.objects.create(
                codigo="PC-I1",
                nome="Indicador Proibido",
                id_setor=procon,
                escopo=EscopoIndicador.SETORIAL,
                tipo_dado=TipoDadoIndicador.NUMERO,
                unidade="registros",
                formula_descricao="Proibido",
                view_origem="vw_ind_pc_proibido",
            )


class EmpresaAndAttendanceIntegrityTest(TestCase):
    """Testa CNPJ numérico/alfanumérico com zeros à esquerda, atendimento, campos dinâmicos e constraints PostgreSQL."""

    def setUp(self):
        call_command("seed_initial", stdout=StringIO())
        self.bp = Sector.objects.get(codigo="BP")
        self.pat = Sector.objects.get(codigo="PAT")
        self.procon = Sector.objects.get(codigo="PROCON")
        self.colab_bp = Users.objects.create(
            matricula="BP-COL-01",
            nome="Colaborador BP",
            senha_hash="hash_bp",
            nivel_acesso=NivelAcesso.COLABORADOR,
            id_setor=self.bp,
        )

    def _make_cnpj(self, base12: str) -> str:
        return base12 + cnpj_check_digits(base12)

    def test_empresa_preserves_leading_zeros_and_accepts_numeric_and_alphanumeric_cnpj(self):
        numeric_cnpj = self._make_cnpj("001234560001")
        alpha_cnpj = self._make_cnpj("12ABC34501DE")

        emp_num = Empresa.objects.create(
            cnpj=f"{numeric_cnpj[:2]}.{numeric_cnpj[2:5]}.{numeric_cnpj[5:8]}/{numeric_cnpj[8:12]}-{numeric_cnpj[12:]}",
            razao_social="Padaria Central Ltda",
            ramo_atividade=RamoAtividade.ALIMENTOS_BEBIDAS,
        )
        emp_num.refresh_from_db()
        self.assertEqual(emp_num.cnpj, numeric_cnpj)
        self.assertTrue(emp_num.cnpj.startswith("00"))

        emp_alpha = Empresa.objects.create(
            cnpj=alpha_cnpj.lower(),
            razao_social="Tech Iracemápolis Inovação",
            ramo_atividade=RamoAtividade.TECNOLOGIA_INFORMATICA,
        )
        emp_alpha.refresh_from_db()
        self.assertEqual(emp_alpha.cnpj, alpha_cnpj)

        with self.assertRaises(ValidationError):
            Empresa.objects.create(
                cnpj=numeric_cnpj,
                razao_social="Duplicada",
                ramo_atividade=RamoAtividade.OUTROS,
            )

        with self.assertRaises(ValidationError):
            Empresa.objects.create(
                cnpj=self._make_cnpj("998877660001"),
                razao_social="Ramo Inválido",
                ramo_atividade="Ramo Livre Inexistente",
            )

        with self.assertRaises(ValidationError):
            validate_cnpj("00000000000000")

    def test_atendimento_referential_integrity_protect_and_date_validation(self):
        emp = Empresa.objects.create(
            cnpj=self._make_cnpj("112223330001"),
            razao_social="Oficina Modelo",
            ramo_atividade=RamoAtividade.OFICINA_MANUTENCAO,
        )
        hoje = timezone.localdate()
        atend = Atendimento.objects.create(
            empresa=emp,
            setor=self.bp,
            colaborador=self.colab_bp,
            data_atendimento=hoje,
            desfecho=DesfechoAtendimento.RESOLVIDO,
        )

        # Exclusão física de usuário ou empresa com atendimento é bloqueada por PROTECT
        with self.assertRaises(ProtectedError):
            self.colab_bp.delete()
        with self.assertRaises(ProtectedError):
            emp.delete()

        # Imutabilidade de setor/empresa/colaborador após registro (RN23)
        atend.setor = self.pat
        with self.assertRaises(ValidationError):
            atend.save()
        atend.refresh_from_db()

        # Data futura recusada (RN09)
        with self.assertRaises(ValidationError):
            Atendimento.objects.create(
                empresa=emp,
                setor=self.bp,
                colaborador=self.colab_bp,
                data_atendimento=hoje + timedelta(days=1),
                desfecho=DesfechoAtendimento.RESOLVIDO,
            )

    def test_composite_declarative_rules_and_typed_specific_values(self):
        # Valida árvore Composite declarativa e bloqueio de chaves inseguras
        spec = parse_condition_spec(
            {
                "all": [
                    {"field": "PT01", "op": "eq", "value": "Encaminhamento a vaga"},
                    {"field": "desfecho", "op": "not_in", "value": ["Pendente"]},
                ]
            }
        )
        self.assertIsInstance(spec, CompositeConditionSpec)
        self.assertIsInstance(spec.children[0], LeafConditionSpec)

        with self.assertRaises(ValidationError):
            parse_validation_spec({"eval": "__import__('os').system('id')"})

        emp = Empresa.objects.create(
            cnpj=self._make_cnpj("334445550001"),
            razao_social="Metalúrgica Alfa",
            ramo_atividade=RamoAtividade.INDUSTRIA_PRODUCAO,
        )
        atend = Atendimento.objects.create(
            empresa=emp,
            setor=self.bp,
            colaborador=self.colab_bp,
            data_atendimento=date(2026, 10, 15),
            desfecho=DesfechoAtendimento.RESOLVIDO,
        )
        bp01 = CampoSetor.objects.get(setor=self.bp, codigo="BP01")
        bp03 = CampoSetor.objects.get(setor=self.bp, codigo="BP03")
        bp08 = CampoSetor.objects.get(setor=self.bp, codigo="BP08")
        pt01 = CampoSetor.objects.get(setor=self.pat, codigo="PT01")

        v1 = ValorCampoAtendimento.objects.create(atendimento=atend, campo=bp01, valor_texto="Liberada")
        v2 = ValorCampoAtendimento.objects.create(atendimento=atend, campo=bp03, valor_decimal=Decimal("45000.50"))
        v3 = ValorCampoAtendimento.objects.create(atendimento=atend, campo=bp08, valor_data=date(2026, 10, 20))

        self.assertEqual(v1.valor_nativo, "Liberada")
        self.assertEqual(v2.valor_nativo, Decimal("45000.50"))
        self.assertEqual(v3.valor_nativo, date(2026, 10, 20))

        # Prevenção de duplicidade de valor para o mesmo (atendimento, campo)
        with self.assertRaises((ValidationError, IntegrityError)):
            with transaction.atomic():
                ValorCampoAtendimento.objects.create(atendimento=atend, campo=bp01, valor_texto="Aprovada")

        # Prevenção de vínculo entre atendimento BP e campo específico do PAT (em Python e por trigger PostgreSQL)
        with self.assertRaises(ValidationError):
            ValorCampoAtendimento.objects.create(atendimento=atend, campo=pt01, valor_texto="Captação de vaga")

        # Teste direto da trigger PostgreSQL contra inserção SQL bruta cruzando setores incompatíveis
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                with connection.cursor() as cur:
                    cur.execute(
                        "INSERT INTO valores_campos_atendimento (id_atendimento, id_campo, valor_texto) VALUES (%s, %s, %s);",
                        [atend.pk, pt01.pk, "Captação de vaga"],
                    )

        # Prevenção de valor fora do domínio fechado da enumeração
        atend2 = Atendimento.objects.create(
            empresa=emp,
            setor=self.bp,
            colaborador=self.colab_bp,
            data_atendimento=date(2026, 10, 16),
            desfecho=DesfechoAtendimento.PENDENTE,
        )
        with self.assertRaises(ValidationError):
            ValorCampoAtendimento.objects.create(atendimento=atend2, campo=bp01, valor_texto="Etapa Inventada")

    def test_audit_table_persists_structured_metadata(self):
        audit = AuditoriaConsultaIA.objects.create(
            usuario=self.colab_bp,
            setor_contexto=self.bp,
            pergunta="Qual o volume de crédito liberado?",
            resposta="",
            periodo_inicio=date(2026, 1, 1),
            periodo_fim=date(2026, 10, 31),
            views_consultadas=["vw_ind_bp_i1_volume_credito"],
            modelo_roteador="qwen2.5:1.5b",
            modelo_resposta="llama3.2:3b",
            latencia_ms=420,
            sucesso=True,
        )
        self.assertEqual(audit.views_consultadas, ["vw_ind_bp_i1_volume_credito"])
