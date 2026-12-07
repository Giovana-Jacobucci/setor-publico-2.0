"""Serviço transacional de conclusão do Primeiro Acesso (Seção 12)."""

from __future__ import annotations

import bcrypt
from django.db import transaction
from rest_framework.exceptions import ValidationError

from users.models import Users
from users.validators import normalize_security_answer, validar_senha

from .audit_service import DatabaseSecurityAuditLogger, SecurityAuditLogger
from .session_service import SessionService


class FirstAccessService:
    """Conclui o primeiro acesso exigindo nova senha forte e frase/resposta de segurança."""

    def __init__(
        self,
        *,
        session_service: SessionService | None = None,
        audit_logger: SecurityAuditLogger | None = None,
    ) -> None:
        self.session_service = session_service or SessionService()
        self.audit_logger = audit_logger or DatabaseSecurityAuditLogger()

    @transaction.atomic
    def complete_first_access(
        self,
        *,
        user: Users,
        pergunta_seguranca: str | None,
        resposta_seguranca: str | None,
        nova_senha: str | None,
        confirmar_nova_senha: str | None = None,
        ip_origem: str | None = None,
        user_agent: str = "",
    ) -> dict[str, object]:
        locked_user = Users.objects.select_for_update(of=("self",)).select_related("id_setor").get(pk=user.pk)

        if not locked_user.primeiro_acesso:
            raise ValidationError({"error": "O primeiro acesso deste usuário já foi realizado."})

        pergunta = str(pergunta_seguranca or "").strip()
        resposta_norm = normalize_security_answer(resposta_seguranca)

        if len(pergunta) < 5:
            raise ValidationError({"error": "Informe uma pergunta de segurança válida (mínimo 5 caracteres)."})
        if len(resposta_norm) < 2:
            raise ValidationError({"error": "Informe uma resposta de segurança válida."})

        validar_senha(nova_senha)
        if confirmar_nova_senha is not None and nova_senha != confirmar_nova_senha:
            raise ValidationError({"error": "A nova senha e a confirmação não coincidem."})

        # Medida de segurança complementar: impede manter exatamente a mesma senha provisória inicial
        if bcrypt.checkpw(nova_senha.encode("utf-8"), locked_user.senha_hash.encode("utf-8")):
            raise ValidationError(
                {"error": "A nova senha deve ser diferente da senha temporária inicial."}
            )

        locked_user.pergunta_seguranca = pergunta
        locked_user.resposta_seguranca_hash = bcrypt.hashpw(
            resposta_norm.encode("utf-8"),
            bcrypt.gensalt(),
        ).decode("utf-8")
        locked_user.senha_hash = bcrypt.hashpw(
            nova_senha.encode("utf-8"),
            bcrypt.gensalt(),
        ).decode("utf-8")
        locked_user.primeiro_acesso = False
        locked_user.save()

        # Invalida autorizações temporárias do estado de primeiro acesso e emite sessão normal
        self.session_service.revoke_all_user_sessions(
            user=locked_user,
            motivo="conclusao_primeiro_acesso",
        )
        tokens = self.session_service.issue_session(
            user=locked_user,
            ip_origem=ip_origem,
            user_agent=user_agent,
        )

        self.audit_logger.log_event(
            tipo_operacao="PRIMEIRO_ACESSO_CONCLUIDO",
            status="SUCESSO",
            usuario_responsavel=locked_user,
            usuario_afetado=locked_user,
            matricula_referencia=locked_user.matricula,
            ip_origem=ip_origem,
        )

        return {
            "message": "Primeiro acesso configurado com sucesso.",
            **tokens,
            "user": {
                "id_usuario": locked_user.id_usuario,
                "matricula": locked_user.matricula,
                "nome": locked_user.nome,
                "funcao": locked_user.funcao,
                "nivel_acesso": locked_user.nivel_acesso,
                "id_setor": locked_user.id_setor.id_setor if locked_user.id_setor else None,
                "codigo_setor": locked_user.id_setor.codigo if locked_user.id_setor else None,
                "nome_setor": locked_user.id_setor.nome if locked_user.id_setor else None,
                "primeiro_acesso": locked_user.primeiro_acesso,
                "ativo": locked_user.ativo,
            },
        }
