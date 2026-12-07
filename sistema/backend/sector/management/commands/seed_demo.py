"""Seed idempotente de dados fictícios para demonstração acadêmica do SIGDEI (bloqueado em produção)."""

from __future__ import annotations

import datetime
import os

import bcrypt
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError

from sector.cnpj import cnpj_check_digits
from sector.factories import AttendanceProcessorFactory
from sector.models import Atendimento, CodigoSetor, DesfechoAtendimento, Empresa, RamoAtividade, Sector
from sector.processors import AttendanceCommand
from users.models import NivelAcesso, Users


class Command(BaseCommand):
    help = "Popula cenário fictício de demonstração (SEBRAE -> Banco do Povo -> PAT + PROCON)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--allow-demo",
            action="store_true",
            help="Confirma execução intencional em ambiente de demonstração.",
        )

    def handle(self, *args, **options):
        app_env = (os.getenv("APP_ENV") or "development").strip().lower()
        if (not settings.DEBUG or app_env == "production") and not options["allow_demo"]:
            raise CommandError(
                "seed_demo bloqueado em ambiente de produção/non-debug. "
                "Use apenas em ambiente isolado de demonstração."
            )

        call_command("seed_initial", verbosity=0)

        setores = {s.codigo: s for s in Sector.objects.all()}
        raw_pw = os.getenv("SIGDEI_DEMO_USER_PASSWORD") or "Demo#Sigdei2026!"
        demo_pw = bcrypt.hashpw(raw_pw.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")

        def ensure_user(matricula: str, nome: str, nivel: str, setor_code: str | None) -> Users:
            user, created = Users.objects.get_or_create(
                matricula=matricula,
                defaults={
                    "nome": nome,
                    "senha_hash": demo_pw,
                    "nivel_acesso": nivel,
                    "id_setor": setores[setor_code] if setor_code else None,
                    "primeiro_acesso": False,
                    "ativo": True,
                },
            )
            if not created and not str(user.senha_hash).startswith("$2"):
                user.senha_hash = demo_pw
                user.save(update_fields=["senha_hash", "atualizado_em"])
            return user

        ensure_user("DEMO-SEC", "Secretário Demonstração", NivelAcesso.SECRETARIO, None)
        u_sb = ensure_user("DEMO-SB", "Colaborador SEBRAE Demo", NivelAcesso.COLABORADOR, CodigoSetor.SEBRAE)
        u_bp = ensure_user("DEMO-BP", "Colaborador BP Demo", NivelAcesso.COLABORADOR, CodigoSetor.BP)
        u_pat = ensure_user("DEMO-PAT", "Colaborador PAT Demo", NivelAcesso.COLABORADOR, CodigoSetor.PAT)
        u_pr = ensure_user("DEMO-PR", "Colaborador PROCON Demo", NivelAcesso.COLABORADOR, CodigoSetor.PROCON)

        def reg(cnpj, setor_code, user_obj, razao, ramo, dt, desfecho, campos):
            proc = AttendanceProcessorFactory.create_for_sector(setor_code)
            proc.process(
                AttendanceCommand(
                    user=user_obj,
                    setor=setores[setor_code],
                    cnpj=cnpj,
                    razao_social=razao,
                    ramo_atividade=ramo,
                    data_atendimento=dt,
                    desfecho=desfecho,
                    campos_especificos=campos,
                )
            )

        cnpj_demo = "11222333000181"
        if not Empresa.objects.filter(cnpj=cnpj_demo).exists() or not Atendimento.objects.filter(empresa__cnpj=cnpj_demo).exists():
            reg(
                cnpj_demo, CodigoSetor.SEBRAE, u_sb, "Empresa Demonstração GAFIA Ltda", RamoAtividade.VAREJO_GERAL,
                datetime.date(2026, 1, 10), DesfechoAtendimento.RESOLVIDO,
                {"SB01": "Orientação individual", "SB02": "Plano de negócio", "SB03": "MEI", "SB07": "5.00"},
            )
            reg(
                cnpj_demo, CodigoSetor.BP, u_bp, None, None,
                datetime.date(2026, 2, 15), DesfechoAtendimento.RESOLVIDO,
                {
                    "BP01": "Liberada", "BP02": "20000.00", "BP03": "20000.00", "BP04": "Capital de giro",
                    "BP05": 12, "BP06": "2026-02-01", "BP08": "2026-02-15", "BP10": 2, "BP12": "Sim",
                },
            )
            reg(
                cnpj_demo, CodigoSetor.PAT, u_pat, None, None,
                datetime.date(2026, 3, 20), DesfechoAtendimento.RESOLVIDO,
                {
                    "PT01": "Captação de vaga", "PT02": 3, "PT03": "5211-10",
                    "PT04": "1–2 SM", "PT05": "Médio", "PT06": False, "PT10": "2026-03-20",
                },
            )
            reg(
                cnpj_demo, CodigoSetor.PROCON, u_pr, None, None,
                datetime.date(2026, 3, 25), DesfechoAtendimento.PENDENTE,
                {"PC01": "Reclamação (CIP)"},
            )

        # Massa rica recente (Agosto a Novembro/2026) para dashboards, evoluções, previsões e relatórios PDF
        c2 = "223334440001" + cnpj_check_digits("223334440001")
        c3 = "334445550001" + cnpj_check_digits("334445550001")
        c4 = "445556660001" + cnpj_check_digits("445556660001")
        c5 = "12ABC34501DE" + cnpj_check_digits("12ABC34501DE")

        if not Empresa.objects.filter(cnpj=c2).exists():
            # Empresa 2: Padaria Modelo Iracemápolis (SEBRAE -> BP -> PAT com contratações em Out-Nov/2026)
            reg(
                c2, CodigoSetor.SEBRAE, u_sb, "Padaria Modelo Iracemápolis Ltda", RamoAtividade.ALIMENTOS_BEBIDAS,
                datetime.date(2026, 8, 12), DesfechoAtendimento.RESOLVIDO,
                {"SB01": "Formalização de MEI", "SB02": "Formalização", "SB03": "MEI", "SB04": True, "SB07": "9.50"},
            )
            reg(
                c2, CodigoSetor.BP, u_bp, None, None,
                datetime.date(2026, 9, 18), DesfechoAtendimento.RESOLVIDO,
                {
                    "BP01": "Liberada", "BP02": "15000.00", "BP03": "15000.00", "BP04": "Investimento fixo",
                    "BP05": 24, "BP06": "2026-09-01", "BP07": "2026-09-10", "BP08": "2026-09-18",
                    "BP10": 3, "BP11": 2, "BP12": "Sim",
                },
            )
            reg(
                c2, CodigoSetor.PAT, u_pat, None, None,
                datetime.date(2026, 10, 5), DesfechoAtendimento.RESOLVIDO,
                {
                    "PT01": "Captação de vaga", "PT02": 4, "PT03": "5211-10",
                    "PT04": "1–2 SM", "PT05": "Médio", "PT06": False, "PT10": "2026-10-05",
                },
            )
            reg(
                c2, CodigoSetor.PAT, u_pat, None, None,
                datetime.date(2026, 11, 10), DesfechoAtendimento.RESOLVIDO,
                {
                    "PT01": "Encaminhamento a vaga", "PT03": "5211-10", "PT07": 6,
                    "PT08": "Contratado", "PT10": "2026-10-20", "PT11": "2026-11-10",
                },
            )

        if not Empresa.objects.filter(cnpj=c3).exists():
            # Empresa 3: Metalúrgica Alfa (BP Liberada Nov/2026 + PAT)
            reg(
                c3, CodigoSetor.BP, u_bp, "Metalúrgica Alfa Fictícia S.A.", RamoAtividade.INDUSTRIA_PRODUCAO,
                datetime.date(2026, 10, 14), DesfechoAtendimento.RESOLVIDO,
                {
                    "BP01": "Liberada", "BP02": "35000.00", "BP03": "30000.00", "BP04": "Capital de giro",
                    "BP05": 36, "BP06": "2026-10-01", "BP07": "2026-10-08", "BP08": "2026-10-14",
                    "BP10": 8, "BP11": 2, "BP12": "Não",
                },
            )
            reg(
                c3, CodigoSetor.BP, u_bp, None, None,
                datetime.date(2026, 11, 12), DesfechoAtendimento.RESOLVIDO,
                {
                    "BP01": "Liberada", "BP02": "25000.00", "BP03": "25000.00", "BP04": "Investimento fixo",
                    "BP05": 24, "BP06": "2026-11-01", "BP07": "2026-11-06", "BP08": "2026-11-12",
                    "BP10": 10, "BP11": 3, "BP12": "Não",
                },
            )
            reg(
                c3, CodigoSetor.PAT, u_pat, None, None,
                datetime.date(2026, 11, 18), DesfechoAtendimento.RESOLVIDO,
                {
                    "PT01": "Captação de vaga", "PT02": 5, "PT03": "5211-10",
                    "PT04": "2–3 SM", "PT05": "Superior", "PT06": True, "PT10": "2026-11-18",
                },
            )

        if not Empresa.objects.filter(cnpj=c4).exists():
            # Empresa 4: Confecções Beta (SEBRAE Curso + BP Indeferida + PROCON)
            reg(
                c4, CodigoSetor.SEBRAE, u_sb, "Confecções Beta Exemplo ME", RamoAtividade.ROUPAS_CALCADOS,
                datetime.date(2026, 10, 22), DesfechoAtendimento.RESOLVIDO,
                {
                    "SB01": "Curso/oficina", "SB02": "Finanças/fluxo de caixa", "SB03": "ME/EPP",
                    "SB05": 15, "SB06": 240, "SB07": "8.80",
                },
            )
            reg(
                c4, CodigoSetor.BP, u_bp, None, None,
                datetime.date(2026, 11, 5), DesfechoAtendimento.PENDENTE,
                {
                    "BP01": "Indeferida", "BP02": "12000.00", "BP04": "Capital de giro",
                    "BP05": 12, "BP06": "2026-10-28", "BP07": "2026-11-05",
                    "BP09": "Restrição cadastral", "BP10": 2, "BP12": "Sim",
                },
            )
            reg(
                c4, CodigoSetor.PROCON, u_pr, None, None,
                datetime.date(2026, 11, 19), DesfechoAtendimento.PENDENTE,
                {"PC01": "Audiência de conciliação"},
            )

        if not Empresa.objects.filter(cnpj=c5).exists():
            # Empresa 5: CNPJ alfanumérico (SEBRAE retorno + Consultoria Nov/2026)
            reg(
                c5, CodigoSetor.SEBRAE, u_sb, "Tech Delta Soluções Fictícias Ltda", RamoAtividade.TECNOLOGIA_INFORMATICA,
                datetime.date(2026, 9, 25), DesfechoAtendimento.RESOLVIDO,
                {"SB01": "Orientação individual", "SB02": "Marketing e vendas", "SB03": "ME/EPP", "SB07": "9.00"},
            )
            reg(
                c5, CodigoSetor.SEBRAE, u_sb, None, None,
                datetime.date(2026, 11, 14), DesfechoAtendimento.RESOLVIDO,
                {"SB01": "Consultoria", "SB02": "Inovação/digitalização", "SB03": "ME/EPP", "SB07": "10.00"},
            )

        self.stdout.write(self.style.SUCCESS("seed_demo concluído com sucesso (dados fictícios idempotentes)."))
