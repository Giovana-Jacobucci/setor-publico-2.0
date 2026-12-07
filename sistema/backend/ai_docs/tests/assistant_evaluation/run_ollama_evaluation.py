"""Avaliação real do Assistente GAFIA contra Ollama (qwen2.5:1.5b + llama3.2:3b) e PostgreSQL."""

from __future__ import annotations

import datetime
import json
import os
import statistics
import sys
import time
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(BASE_DIR))
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "app.settings")

import django  # noqa: E402

django.setup()

from django.contrib.auth.hashers import make_password  # noqa: E402
from django.core.management import call_command  # noqa: E402
from django.db import connection  # noqa: E402
from django.test.utils import setup_databases, teardown_databases  # noqa: E402

from ai_docs.models import MensagemAssistente  # noqa: E402
from ai_docs.orchestrator import AssistantOrchestrator  # noqa: E402
from ai_docs.services.health_service import AssistantHealthService  # noqa: E402
from sector.factories import AttendanceProcessorFactory  # noqa: E402
from sector.models import (  # noqa: E402
    CodigoSetor,
    DesfechoAtendimento,
    RamoAtividade,
    Sector,
)
from sector.processors import AttendanceCommand  # noqa: E402
from users.models import NivelAcesso, Users  # noqa: E402


def _seed_demo_dataset():
    call_command("seed_initial", verbosity=0)
    bp = Sector.objects.get(codigo=CodigoSetor.BP)
    pat = Sector.objects.get(codigo=CodigoSetor.PAT)
    sebrae = Sector.objects.get(codigo=CodigoSetor.SEBRAE)
    procon = Sector.objects.get(codigo=CodigoSetor.PROCON)

    pw_hash = make_password("Str0ng#EvalPassword1")
    sec = Users.objects.create(
        matricula="009901",
        nome="Secretario Avaliacao IA",
        senha_hash=pw_hash,
        nivel_acesso=NivelAcesso.SECRETARIO,
        id_setor=None,
        primeiro_acesso=False,
    )
    colab_sb = Users.objects.create(
        matricula="009902",
        nome="Colaborador SEBRAE Eval",
        senha_hash=pw_hash,
        nivel_acesso=NivelAcesso.COLABORADOR,
        id_setor=sebrae,
        primeiro_acesso=False,
    )
    colab_bp = Users.objects.create(
        matricula="009903",
        nome="Colaborador BP Eval",
        senha_hash=pw_hash,
        nivel_acesso=NivelAcesso.COLABORADOR,
        id_setor=bp,
        primeiro_acesso=False,
    )
    colab_pat = Users.objects.create(
        matricula="009904",
        nome="Colaborador PAT Eval",
        senha_hash=pw_hash,
        nivel_acesso=NivelAcesso.COLABORADOR,
        id_setor=pat,
        primeiro_acesso=False,
    )
    colab_procon = Users.objects.create(
        matricula="009905",
        nome="Colaborador PROCON Eval",
        senha_hash=pw_hash,
        nivel_acesso=NivelAcesso.COLABORADOR,
        id_setor=procon,
        primeiro_acesso=False,
    )

    def reg(setor_obj, user_obj, cnpj, razao, ramo, dt, desfecho, campos):
        proc = AttendanceProcessorFactory.create_for_sector(setor_obj.codigo)
        proc.process(
            AttendanceCommand(
                user=user_obj,
                setor=setor_obj,
                cnpj=cnpj,
                razao_social=razao,
                ramo_atividade=ramo,
                data_atendimento=dt,
                desfecho=desfecho,
                campos_especificos=campos,
            )
        )

    reg(
        sebrae, colab_sb, "11222333000181", "Empresa Demonstracao GAFIA Ltda", RamoAtividade.VAREJO_GERAL,
        datetime.date(2026, 1, 10), DesfechoAtendimento.RESOLVIDO,
        {"SB01": "Orientação individual", "SB02": "Plano de negócio", "SB03": "MEI", "SB07": "5.00"},
    )
    reg(
        bp, colab_bp, "11222333000181", None, None,
        datetime.date(2026, 2, 15), DesfechoAtendimento.RESOLVIDO,
        {
            "BP01": "Liberada", "BP02": "20000.00", "BP03": "20000.00", "BP04": "Capital de giro",
            "BP05": 24, "BP06": "2026-02-01", "BP08": "2026-02-15", "BP10": 2, "BP12": "Sim",
        },
    )
    reg(
        pat, colab_pat, "11222333000181", None, None,
        datetime.date(2026, 3, 20), DesfechoAtendimento.RESOLVIDO,
        {
            "PT01": "Captação de vaga", "PT02": 3, "PT03": "5211-10",
            "PT04": "1–2 SM", "PT05": "Médio", "PT06": False, "PT10": "2026-03-20",
        },
    )
    # Registro PROCON para validar invariância durante consultas da IA
    reg(
        procon, colab_procon, "11222333000181", None, None,
        datetime.date(2026, 3, 25), DesfechoAtendimento.PENDENTE,
        {"PC01": "Reclamação (CIP)"},
    )
    return sec


def main():
    old_config = setup_databases(verbosity=0, interactive=False)
    try:
        user = _seed_demo_dataset()
        health = AssistantHealthService().check_status()
        dataset_path = Path(__file__).resolve().parent / "dataset_v2_parte8.json"
        cases = json.loads(dataset_path.read_text(encoding="utf-8"))

        orchestrator = AssistantOrchestrator()
        results = []
        latencies = []
        mem_conv_id = None

        for idx, case in enumerate(cases, start=1):
            conv_id = mem_conv_id if case["categoria"] == "memoria_2" else None
            t0 = time.perf_counter()
            res = orchestrator.handle_question(
                user=user,
                question=case["pergunta"],
                conversation_id=conv_id,
            )
            elapsed_ms = int((time.perf_counter() - t0) * 1000)
            latencies.append(elapsed_ms)

            if case["categoria"] == "memoria_1":
                mem_conv_id = res.get("conversation_id")

            msg = (
                MensagemAssistente.objects.filter(
                    conversa_id=res.get("conversation_id"), papel="ASSISTENTE"
                )
                .order_by("-criado_em")
                .first()
            )
            intencao_obtida = msg.intencao if msg else None
            results.append({
                "id": case["id"],
                "categoria": case["categoria"],
                "pergunta": case["pergunta"],
                "intencao_esperada": case["intencao_esperada"],
                "intencao_obtida": intencao_obtida,
                "indicador_esperado": case["indicador_esperado"],
                "ferramenta_esperada": case["ferramenta_esperada"],
                "status_contrato": res.get("status"),
                "modo_resposta": res.get("modo_resposta"),
                "fontes": res.get("fontes"),
                "resultados": res.get("resultados"),
                "resposta": res.get("resposta"),
                "avisos": res.get("avisos"),
                "elapsed_ms": elapsed_ms,
            })
            print(
                f"[{idx}/{len(cases)}] {case['id']} -> status={res.get('status')} "
                f"int={intencao_obtida} modo={res.get('modo_resposta')} "
                f"res={len(res.get('resultados') or [])} ({elapsed_ms} ms)"
            )

        sorted_lat = sorted(latencies)
        p95_idx = min(len(sorted_lat) - 1, max(0, int(0.95 * len(sorted_lat)) - 1))
        summary = {
            "health": health,
            "total_cases": len(results),
            "latencies_ms": {
                "min": min(latencies),
                "median": statistics.median(latencies),
                "mean": round(statistics.mean(latencies), 1),
                "p95": sorted_lat[p95_idx],
                "max": max(latencies),
                "cold_first_ms": latencies[0] if latencies else None,
            },
            "results": results,
        }
        out_path = BASE_DIR.parents[1] / "docs" / "evidencias" / "ollama_evaluation_parte8.json"
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        print(f"SAVED EVALUATION REPORT TO: {out_path}")
    finally:
        teardown_databases(old_config, verbosity=0)


if __name__ == "__main__":
    main()
