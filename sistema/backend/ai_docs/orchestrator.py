"""Orquestrador Python do Assistente GAFIA com máquina de estados, prevenção de loops e auditoria."""

from __future__ import annotations

from datetime import date
import os
import time
from typing import Any

from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError

from ai_docs.adapters.llama_adapter import LlamaAdapter, ResponseGenerator
from ai_docs.adapters.qwen_adapter import IntentClassifier, QwenAdapter
from ai_docs.clients.ollama_client import OllamaUnavailableError
from ai_docs.contracts import AssistantState, GeneratedResponse, IntentClassification
from ai_docs.models import ConversaAssistente, MensagemAssistente, PapelMensagem
from ai_docs.prompts.prompt_versions import PROMPT_VERSION
from ai_docs.services.date_resolver import resolve_period
from ai_docs.tools.registry import ToolRegistry
from ai_docs.validators.intent_validator import (
    deterministic_classify_fallback,
    is_suspicious_prompt,
    looks_like_indicator_or_forecast_query,
    validate_model_intent,
)
from ai_docs.validators.response_validator import (
    build_deterministic_response,
    validate_generated_response,
)
from sector.models import AuditoriaConsultaIA
from users.models import Users
from users.policies import can_access_assistant


class AssistantOrchestrator:
    """Controla integralmente o fluxo do assistente sem delegar autonomia irrestrita aos LLMs."""

    def __init__(
        self,
        *,
        classifier: IntentClassifier | None = None,
        generator: ResponseGenerator | None = None,
        tool_registry: ToolRegistry | None = None,
    ) -> None:
        self.classifier = classifier or QwenAdapter()
        self.generator = generator or LlamaAdapter()
        self.tool_registry = tool_registry or ToolRegistry()
        self.max_question_len = int(os.getenv("ASSISTANT_MAX_QUESTION_LENGTH", "1500"))
        self.max_router_retries = min(2, int(os.getenv("OLLAMA_MAX_ROUTER_RETRIES", "1")))
        self.max_response_retries = min(2, int(os.getenv("OLLAMA_MAX_RESPONSE_RETRIES", "1")))
        self.max_tool_calls = min(3, int(os.getenv("OLLAMA_MAX_TOOL_CALLS", "3")))
        self.total_timeout_s = float(os.getenv("ASSISTANT_TOTAL_TIMEOUT_SECONDS", "90"))

    def handle_question(
        self,
        *,
        user: Users,
        question: str,
        conversation_id: str | None = None,
        explicit_period: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        t0 = time.perf_counter()
        state = AssistantState.RECEBIDA

        # 1. Autorização estrita (Secretário e Gestor apenas)
        state = AssistantState.VALIDANDO_USUARIO
        if not can_access_assistant(user):
            raise PermissionDenied("O Assistente GAFIA é restrito a Secretário e Gestores.")

        clean_question = str(question or "").strip()
        if not clean_question:
            raise ValidationError({"pergunta": "Informe uma pergunta para o assistente."})
        if len(clean_question) > self.max_question_len:
            raise ValidationError(
                {"pergunta": f"A pergunta excede o limite de {self.max_question_len} caracteres."}
            )

        # 2. Isolamento estrito de conversa por usuário autenticado
        conversa = self._get_or_create_conversation(user=user, conversation_id=conversation_id, title=clean_question)
        previous_period = (
            (conversa.ultimo_periodo_inicio, conversa.ultimo_periodo_fim)
            if conversa.ultimo_periodo_inicio and conversa.ultimo_periodo_fim
            else None
        )
        conv_context = {
            "ultimo_indicador": conversa.ultimo_indicador or None,
            "ultimo_setor": conversa.ultimo_setor or None,
            "ultima_intencao": conversa.ultima_intencao or None,
            "esclarecimento_pendente": conversa.esclarecimento_pendente or None,
        }

        catalog = self.tool_registry.facade.get_authorized_catalog(user=user)
        catalog_summary = [
            {
                "codigo": ind.codigo,
                "nome": ind.nome,
                "setor": ind.id_setor.codigo if ind.id_setor_id else "CRUZADO",
            }
            for ind in catalog
        ]
        allowed_codes = {ind.codigo for ind in catalog}
        allowed_tools = set(self.tool_registry.list_tool_names())

        # 3. Pré-filtro determinístico de segurança + Classificação de intenção via Qwen
        state = AssistantState.CLASSIFICANDO_INTENCAO
        avisos: list[str] = []
        used_fallback_router = False
        classification: IntentClassification

        if is_suspicious_prompt(clean_question):
            classification = IntentClassification(intencao="FORA_DO_ESCOPO")
        else:
            try:
                classification = self._classify_with_retry(
                    question=clean_question,
                    catalog_summary=catalog_summary,
                    allowed_tools=allowed_tools,
                    allowed_codes=allowed_codes,
                    conv_context=conv_context,
                )
                if classification.intencao == "PERGUNTA_GERAL" and looks_like_indicator_or_forecast_query(clean_question):
                    used_fallback_router = True
                    classification = deterministic_classify_fallback(
                        question=clean_question,
                        allowed_indicator_codes=allowed_codes,
                    )
            except (OllamaUnavailableError, ValueError, TimeoutError):
                used_fallback_router = True
                avisos.append("Classificação assistida por mecanismo determinístico devido à indisponibilidade/limitação do roteador.")
                classification = deterministic_classify_fallback(
                    question=clean_question,
                    allowed_indicator_codes=allowed_codes,
                )

        # 4. Tratamento de Saudações, Esclarecimentos e Fora do Escopo
        if classification.intencao == "SAUDACAO":
            resp_text = (
                "Olá! Sou o Assistente GAFIA. Posso consultar e explicar os indicadores setoriais "
                "e cruzados (IC-01 a IC-04) do SIGDEI conforme suas permissões."
            )
            return self._finalize(
                user=user,
                conversa=conversa,
                question=clean_question,
                classification=classification,
                response_text=resp_text,
                modo_resposta="DETERMINISTICO",
                resultados=[],
                views=[],
                periodo=None,
                avisos=avisos,
                status_contrato="OK",
                t0=t0,
            )

        if classification.intencao == "FORA_DO_ESCOPO":
            resp_text = (
                "Esta solicitação está fora do escopo do Assistente GAFIA. "
                "Consulto apenas indicadores oficiais autorizados (sem alterar dados, executar SQL ou acessar registros sigilosos do PROCON)."
            )
            return self._finalize(
                user=user,
                conversa=conversa,
                question=clean_question,
                classification=classification,
                response_text=resp_text,
                modo_resposta="DETERMINISTICO",
                resultados=[],
                views=[],
                periodo=None,
                avisos=avisos,
                status_contrato="FORA_DO_ESCOPO",
                t0=t0,
            )

        if classification.intencao == "PERGUNTA_GERAL":
            p_inicio, p_fim = resolve_period(
                question=clean_question,
                explicit_period=explicit_period,
                previous_period=previous_period,
            )
            ctx_resultados: list[dict[str, Any]] = []
            ctx_views: list[str] = []
            try:
                summary_out = self.tool_registry.execute(
                    name="consultar_resumo_autorizado",
                    user=user,
                    params={"data_inicio": p_inicio.isoformat(), "data_fim": p_fim.isoformat()},
                )
                ctx_resultados = summary_out.get("resultados", [])
                ctx_views = summary_out.get("views", [])
            except Exception:
                ctx_resultados = []
                ctx_views = []

            general_sources = self._build_sources(resultados=ctx_resultados, p_inicio=p_inicio, p_fim=p_fim) if ctx_resultados else [
                {
                    "tipo": "IA_GERAL",
                    "descricao": f"Resposta analítica/conceitual gerada por {getattr(self.generator, 'model_name', 'llama3.2:3b')} sem alteração de dados oficiais.",
                }
            ]
            state = AssistantState.GERANDO_RESPOSTA
            gen_response = self._generate_with_retry(
                question=clean_question,
                resultados=ctx_resultados,
                fontes=general_sources,
            )
            if gen_response is None:
                avisos.append("Modelo generativo temporariamente indisponível para resposta geral.")
                resp_text = (
                    build_deterministic_response(ctx_resultados)
                    if ctx_resultados
                    else "O modelo generativo local está temporariamente indisponível para perguntas abertas. "
                    "Você pode consultar indicadores oficiais específicos pelo código (ex.: BP-I1, PT-I1, SB-I1, IC-01)."
                )
                modo = "DETERMINISTICO"
            else:
                resp_text = gen_response.texto
                modo = "IA" if not used_fallback_router else "HIBRIDO"
            return self._finalize(
                user=user,
                conversa=conversa,
                question=clean_question,
                classification=classification,
                response_text=resp_text,
                modo_resposta=modo,
                resultados=ctx_resultados,
                views=ctx_views,
                fontes=general_sources,
                periodo=(p_inicio, p_fim),
                avisos=avisos,
                status_contrato="OK",
                t0=t0,
            )

        if classification.necessita_esclarecimento or classification.intencao == "ESCLARECER_PERGUNTA":
            clarif = (
                classification.pergunta_esclarecimento
                or "Poderia especificar qual indicador, setor ou período deseja consultar?"
            )
            conversa.esclarecimento_pendente = clarif[:255]
            conversa.save(update_fields=["esclarecimento_pendente", "atualizado_em"])
            return self._finalize(
                user=user,
                conversa=conversa,
                question=clean_question,
                classification=classification,
                response_text=clarif,
                modo_resposta="DETERMINISTICO",
                resultados=[],
                views=[],
                periodo=None,
                avisos=avisos,
                status_contrato="NECESSITA_ESCLARECIMENTO",
                opcoes=classification.opcoes_esclarecimento,
                t0=t0,
            )

        # 5. Resolução determinística de parâmetros e período + continuação de memória
        state = AssistantState.VALIDANDO_PARAMETROS
        p_inicio, p_fim = resolve_period(
            question=clean_question,
            explicit_period=explicit_period,
            relative_hint=str(classification.parametros.get("periodo_relativo") or ""),
            previous_period=previous_period,
        )
        tool_name, tool_params = self._prepare_tool_call(
            classification=classification,
            conversa=conversa,
            p_inicio=p_inicio,
            p_fim=p_fim,
        )

        # 6. Execução controlada da ferramenta no registro fechado (IndicatorFacade -> PostgreSQL)
        state = AssistantState.EXECUTANDO_FERRAMENTA
        tool_output = self.tool_registry.execute(name=tool_name, user=user, params=tool_params)
        resultados: list[dict[str, Any]] = tool_output.get("resultados", [])
        views: list[str] = tool_output.get("views", [])

        # Atualiza contexto conversacional isolado
        first_code = ""
        if resultados:
            first_code = str(resultados[0].get("codigo") or "")
        conversa.ultimo_indicador = first_code or conversa.ultimo_indicador
        conversa.ultimo_periodo_inicio = p_inicio
        conversa.ultimo_periodo_fim = p_fim
        conversa.ultima_intencao = classification.intencao
        conversa.esclarecimento_pendente = ""
        conversa.save(
            update_fields=[
                "ultimo_indicador",
                "ultimo_periodo_inicio",
                "ultimo_periodo_fim",
                "ultima_intencao",
                "esclarecimento_pendente",
                "atualizado_em",
            ]
        )

        fontes = self._build_sources(resultados=resultados, p_inicio=p_inicio, p_fim=p_fim)

        # 7. Geração de resposta via Llama (fora de transação!) com fallback determinístico seguro
        elapsed_so_far = time.perf_counter() - t0
        gen_response: GeneratedResponse | None = None
        if elapsed_so_far < self.total_timeout_s:
            state = AssistantState.GERANDO_RESPOSTA
            gen_response = self._generate_with_retry(
                question=clean_question,
                resultados=resultados,
                fontes=fontes,
            )

        if gen_response is None:
            avisos.append(
                "A interpretação por inteligência artificial está temporariamente indisponível; "
                "exibindo resposta determinística com os dados oficiais."
            )
            final_text = build_deterministic_response(resultados)
            modo = "DETERMINISTICO"
        else:
            final_text = gen_response.texto
            modo = "IA" if not used_fallback_router else "HIBRIDO"

        return self._finalize(
            user=user,
            conversa=conversa,
            question=clean_question,
            classification=classification,
            response_text=final_text,
            modo_resposta=modo,
            resultados=resultados,
            views=views,
            fontes=fontes,
            periodo=(p_inicio, p_fim),
            avisos=avisos,
            status_contrato="OK",
            t0=t0,
        )

    def _classify_with_retry(
        self,
        *,
        question: str,
        catalog_summary: list[dict[str, str]],
        allowed_tools: set[str],
        allowed_codes: set[str],
        conv_context: dict[str, Any],
    ) -> IntentClassification:
        last_exc: Exception | None = None
        for _ in range(self.max_router_retries + 1):
            try:
                raw, p_tok, e_tok = self.classifier.classify(
                    question=question,
                    authorized_catalog_summary=catalog_summary,
                    authorized_tools=sorted(allowed_tools),
                    conversation_context=conv_context,
                )
                cls = validate_model_intent(
                    raw,
                    allowed_tools=allowed_tools,
                    allowed_indicator_codes=allowed_codes,
                )
                return IntentClassification(
                    intencao=cls.intencao,
                    funcao=cls.funcao,
                    parametros=cls.parametros,
                    necessita_esclarecimento=cls.necessita_esclarecimento,
                    pergunta_esclarecimento=cls.pergunta_esclarecimento,
                    prompt_tokens=p_tok,
                    eval_tokens=e_tok,
                )
            except (OllamaUnavailableError, ValueError, TypeError) as exc:
                last_exc = exc
                if isinstance(exc, OllamaUnavailableError):
                    break
        assert last_exc is not None
        raise last_exc

    def _generate_with_retry(
        self,
        *,
        question: str,
        resultados: list[dict[str, Any]],
        fontes: list[dict[str, Any]],
    ) -> GeneratedResponse | None:
        for _ in range(self.max_response_retries + 1):
            try:
                gen = self.generator.generate(
                    question=question,
                    official_results=resultados,
                    sources=fontes,
                )
                if validate_generated_response(text=gen.texto, official_results=resultados):
                    return gen
            except OllamaUnavailableError:
                return None
            except Exception:
                continue
        return None

    def _prepare_tool_call(
        self,
        *,
        classification: IntentClassification,
        conversa: ConversaAssistente,
        p_inicio: date,
        p_fim: date,
    ) -> tuple[str, dict[str, Any]]:
        fn = classification.funcao or "consultar_resumo_autorizado"
        raw_params = dict(classification.parametros or {})
        raw_params.pop("periodo_relativo", None)

        code = raw_params.get("codigo_indicador") or (conversa.ultimo_indicador if fn in {"consultar_indicador", "comparar_periodos", "consultar_evolucao", "consultar_definicao_indicador", "projetar_tendencia_indicador"} else None)

        if fn == "projetar_tendencia_indicador":
            if not code:
                return "consultar_resumo_autorizado", {"data_inicio": p_inicio.isoformat(), "data_fim": p_fim.isoformat()}
            return fn, {
                "codigo_indicador": code,
                "data_inicio": raw_params.get("data_inicio") or p_inicio.isoformat(),
                "data_fim": raw_params.get("data_fim") or p_fim.isoformat(),
                "horizonte_meses": int(raw_params.get("horizonte_meses") or 3),
            }

        if fn == "consultar_definicao_indicador":
            if not code:
                return "consultar_resumo_autorizado", {"data_inicio": p_inicio.isoformat(), "data_fim": p_fim.isoformat()}
            return fn, {"codigo_indicador": code}

        if fn == "comparar_periodos":
            if not code:
                return "consultar_resumo_autorizado", {"data_inicio": p_inicio.isoformat(), "data_fim": p_fim.isoformat()}
            # Se Período A/B não veio completo, compara mês anterior vs período atual
            if not all(k in raw_params for k in ("inicio_a", "fim_a", "inicio_b", "fim_b")):
                prev_start, prev_end = resolve_period(question="mes passado")
                return fn, {
                    "codigo_indicador": code,
                    "inicio_a": prev_start.isoformat(),
                    "fim_a": prev_end.isoformat(),
                    "inicio_b": p_inicio.isoformat(),
                    "fim_b": p_fim.isoformat(),
                }
            return fn, {
                "codigo_indicador": code,
                "inicio_a": raw_params["inicio_a"],
                "fim_a": raw_params["fim_a"],
                "inicio_b": raw_params["inicio_b"],
                "fim_b": raw_params["fim_b"],
            }

        if fn == "consultar_evolucao":
            if not code:
                return "consultar_resumo_autorizado", {"data_inicio": p_inicio.isoformat(), "data_fim": p_fim.isoformat()}
            return fn, {
                "codigo_indicador": code,
                "data_inicio": raw_params.get("data_inicio") or p_inicio.isoformat(),
                "data_fim": raw_params.get("data_fim") or p_fim.isoformat(),
                "granularidade": raw_params.get("granularidade") or "mensal",
            }

        if fn == "consultar_indicador":
            if not code:
                return "consultar_resumo_autorizado", {"data_inicio": p_inicio.isoformat(), "data_fim": p_fim.isoformat()}
            return fn, {
                "codigo_indicador": code,
                "data_inicio": raw_params.get("data_inicio") or p_inicio.isoformat(),
                "data_fim": raw_params.get("data_fim") or p_fim.isoformat(),
            }

        if fn == "consultar_indicadores_cruzados":
            params: dict[str, Any] = {
                "data_inicio": raw_params.get("data_inicio") or p_inicio.isoformat(),
                "data_fim": raw_params.get("data_fim") or p_fim.isoformat(),
            }
            if isinstance(raw_params.get("indicadores"), list):
                params["indicadores"] = raw_params["indicadores"]
            return fn, params

        if fn == "consultar_indicadores_setoriais":
            params = {
                "data_inicio": raw_params.get("data_inicio") or p_inicio.isoformat(),
                "data_fim": raw_params.get("data_fim") or p_fim.isoformat(),
            }
            if raw_params.get("setor"):
                params["setor"] = raw_params["setor"]
            return fn, params

        return "consultar_resumo_autorizado", {
            "data_inicio": p_inicio.isoformat(),
            "data_fim": p_fim.isoformat(),
        }

    @staticmethod
    def _build_sources(
        *,
        resultados: list[dict[str, Any]],
        p_inicio: date,
        p_fim: date,
    ) -> list[dict[str, Any]]:
        fontes = []
        for res in resultados:
            if "consolidado" in res:
                res = res["consolidado"]
            fontes.append(
                {
                    "indicador": res.get("codigo"),
                    "nome": res.get("nome"),
                    "setores": res.get("setores") or ([res.get("setor")] if res.get("setor") else []),
                    "periodo": res.get("periodo") or {"inicio": p_inicio.isoformat(), "fim": p_fim.isoformat()},
                    "view": res.get("fonte"),
                }
            )
        return fontes

    @staticmethod
    def _get_or_create_conversation(*, user: Users, conversation_id: str | None, title: str) -> ConversaAssistente:
        if conversation_id:
            conv = ConversaAssistente.objects.filter(pk=conversation_id, usuario=user, ativa=True).first()
            if conv is None:
                raise NotFound("Conversa não encontrada ou não pertence ao usuário autenticado.")
            return conv
        return ConversaAssistente.objects.create(
            usuario=user,
            titulo=title[:120],
        )

    def _finalize(
        self,
        *,
        user: Users,
        conversa: ConversaAssistente,
        question: str,
        classification: IntentClassification,
        response_text: str,
        modo_resposta: str,
        resultados: list[dict[str, Any]],
        views: list[str],
        periodo: tuple[date, date] | None,
        avisos: list[str],
        status_contrato: str,
        t0: float,
        fontes: list[dict[str, Any]] | None = None,
        opcoes: list[str] | None = None,
    ) -> dict[str, Any]:
        latencia_ms = int((time.perf_counter() - t0) * 1000)

        MensagemAssistente.objects.create(
            conversa=conversa,
            papel=PapelMensagem.USUARIO,
            conteudo=question,
            intencao=classification.intencao,
        )
        MensagemAssistente.objects.create(
            conversa=conversa,
            papel=PapelMensagem.ASSISTENTE,
            conteudo=response_text,
            intencao=classification.intencao,
            modo_resposta=modo_resposta,
            resultados_json=resultados,
            fontes_json=fontes or [],
            avisos_json=avisos,
        )

        audit = AuditoriaConsultaIA.objects.create(
            usuario=user,
            setor_contexto=user.id_setor,
            pergunta=question,
            resposta=response_text,
            periodo_inicio=periodo[0] if periodo else None,
            periodo_fim=periodo[1] if periodo else None,
            views_consultadas=views,
            modelo_roteador=getattr(self.classifier, "model_name", "deterministic"),
            modelo_resposta=getattr(self.generator, "model_name", "deterministic") if modo_resposta == "IA" else "deterministic",
            latencia_ms=latencia_ms,
            sucesso=status_contrato in {"OK", "NECESSITA_ESCLARECIMENTO"},
            erro_detalhe=status_contrato if status_contrato not in {"OK", "NECESSITA_ESCLARECIMENTO"} else "",
        )

        payload: dict[str, Any] = {
            "status": status_contrato,
            "resposta": response_text,
            "resultados": resultados,
            "fontes": fontes or [],
            "conversation_id": str(conversa.id_conversa),
            "audit_id": audit.id_auditoria,
            "modo_resposta": modo_resposta,
            "modelo_ativo": getattr(self.generator, "model_name", "llama3.2:3b"),
            "prompt_version": PROMPT_VERSION,
            "latencia_ms": latencia_ms,
            "avisos": avisos,
        }
        if opcoes:
            payload["opcoes"] = opcoes
        return payload
