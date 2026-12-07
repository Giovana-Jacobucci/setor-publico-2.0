"""Serviço de gerenciamento de usuários (RF02, RF05–RF08, RF28, US01, US05, US06)."""

from __future__ import annotations

from django.db import transaction
from django.db.models import Q, QuerySet
from django.db.models.deletion import ProtectedError
from rest_framework.exceptions import PermissionDenied, ValidationError

from users.models import NivelAcesso, Users
from users.policies import can_manage_users, scope_users_queryset

from .audit_service import DatabaseSecurityAuditLogger, SecurityAuditLogger
from .session_service import SessionService


ALLOWED_USER_ORDERING = {
    "nome": "nome",
    "-nome": "-nome",
    "matricula": "matricula",
    "-matricula": "-matricula",
    "id_usuario": "id_usuario",
    "-id_usuario": "-id_usuario",
}


class UserService:
    """Coordena consulta segregada, cadastro e exclusão/desativação segura de usuários."""

    def __init__(
        self,
        *,
        session_service: SessionService | None = None,
        audit_logger: SecurityAuditLogger | None = None,
    ) -> None:
        self.session_service = session_service or SessionService()
        self.audit_logger = audit_logger or DatabaseSecurityAuditLogger()

    def list_users(
        self,
        *,
        actor: Users,
        search: str | None = None,
        setor_param: str | None = None,
        ativo_param: str | None = None,
        ordering: str | None = None,
    ) -> QuerySet[Users]:
        base_qs = Users.objects.select_related("id_setor").all()
        qs = scope_users_queryset(actor, base_qs)

        termo = (search or "").strip()
        if termo:
            qs = qs.filter(Q(nome__icontains=termo) | Q(matricula__icontains=termo))

        # RF08: filtro por setor aplicável apenas ao Secretário (Gestor não amplia escopo via parâmetro)
        if actor.nivel_acesso == NivelAcesso.SECRETARIO and setor_param and setor_param.lower() != "todos":
            if setor_param.isdigit():
                qs = qs.filter(id_setor_id=int(setor_param))
            else:
                qs = qs.filter(id_setor__codigo__iexact=setor_param.strip())

        if ativo_param in {"true", "1"}:
            qs = qs.filter(ativo=True)
        elif ativo_param in {"false", "0"}:
            qs = qs.filter(ativo=False)

        order_field = ALLOWED_USER_ORDERING.get(ordering or "nome", "nome")
        return qs.order_by(order_field, "id_usuario")

    @transaction.atomic
    def create_user(
        self,
        *,
        actor: Users,
        serializer,
        ip_origem: str | None = None,
    ) -> Users:
        if not can_manage_users(actor):
            self.audit_logger.log_event(
                tipo_operacao="CADASTRO_USUARIO",
                status="NEGADO",
                usuario_responsavel=actor,
                matricula_referencia=actor.matricula,
                ip_origem=ip_origem,
            )
            raise PermissionDenied("Apenas o Secretário pode cadastrar usuários.")

        novo_usuario = serializer.save()
        self.audit_logger.log_event(
            tipo_operacao="CADASTRO_USUARIO",
            status="SUCESSO",
            usuario_responsavel=actor,
            usuario_afetado=novo_usuario,
            matricula_referencia=novo_usuario.matricula,
            ip_origem=ip_origem,
            metadados={
                "nivel_acesso": novo_usuario.nivel_acesso,
                "id_setor": novo_usuario.id_setor_id,
            },
        )
        return novo_usuario

    @transaction.atomic
    def delete_or_deactivate_user(
        self,
        *,
        actor: Users,
        target: Users,
        ip_origem: str | None = None,
    ) -> dict[str, object]:
        if not can_manage_users(actor):
            self.audit_logger.log_event(
                tipo_operacao="EXCLUSAO_USUARIO",
                status="NEGADO",
                usuario_responsavel=actor,
                usuario_afetado=target,
                matricula_referencia=target.matricula,
                ip_origem=ip_origem,
            )
            raise PermissionDenied("Apenas o Secretário pode excluir ou desativar usuários.")

        locked_target = Users.objects.select_for_update().get(pk=target.pk)

        if locked_target.id_usuario == actor.id_usuario:
            raise ValidationError({"error": "Você não pode excluir ou desativar seu próprio usuário."})

        if locked_target.nivel_acesso == NivelAcesso.SECRETARIO and locked_target.ativo:
            outros_secretarios = (
                Users.objects.filter(nivel_acesso=NivelAcesso.SECRETARIO, ativo=True)
                .exclude(pk=locked_target.pk)
                .count()
            )
            if outros_secretarios == 0:
                raise ValidationError(
                    {"error": "Não é permitido excluir ou desativar o último Secretário ativo do sistema."}
                )

        has_attendances = locked_target.atendimentos.exists()
        if not has_attendances:
            try:
                target_id = locked_target.id_usuario
                target_mat = locked_target.matricula
                self.session_service.revoke_all_user_sessions(
                    user=locked_target,
                    motivo="exclusao_usuario",
                )
                with transaction.atomic():
                    locked_target.delete()
                self.audit_logger.log_event(
                    tipo_operacao="EXCLUSAO_USUARIO",
                    status="SUCESSO",
                    usuario_responsavel=actor,
                    matricula_referencia=target_mat,
                    ip_origem=ip_origem,
                    metadados={"modo": "exclusao_fisica", "id_usuario_removido": target_id},
                )
                return {
                    "acao": "excluido",
                    "status_code": 204,
                    "message": "Usuário excluído com sucesso.",
                }
            except ProtectedError:
                pass

        # Preservação histórica: desativa logicamente e revoga sessões imediatamente (US06)
        locked_target.ativo = False
        locked_target.save(update_fields=["ativo", "atualizado_em"])
        self.session_service.revoke_all_user_sessions(
            user=locked_target,
            motivo="desativacao_usuario",
        )
        self.audit_logger.log_event(
            tipo_operacao="DESATIVACAO_USUARIO",
            status="SUCESSO",
            usuario_responsavel=actor,
            usuario_afetado=locked_target,
            matricula_referencia=locked_target.matricula,
            ip_origem=ip_origem,
            metadados={"modo": "inativacao_logica"},
        )
        return {
            "acao": "desativado",
            "status_code": 200,
            "message": "Usuário possui atendimentos registrados e foi desativado com preservação da autoria.",
        }
