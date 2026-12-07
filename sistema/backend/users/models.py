import uuid

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q


class NivelAcesso(models.TextChoices):
    SECRETARIO = "Secretário", "Secretário"
    GESTOR = "Gestor", "Gestor"
    COLABORADOR = "Colaborador", "Colaborador"


class Users(models.Model):
    """Entidade oficial de usuários do SIGDEI (perfis: Secretário, Gestor, Colaborador)."""

    id_usuario = models.AutoField(primary_key=True)
    matricula = models.CharField(max_length=100, unique=True)
    nome = models.CharField(max_length=255)
    senha_hash = models.CharField(max_length=255)

    funcao = models.CharField(
        max_length=255,
        null=True,
        blank=True,
    )

    nivel_acesso = models.CharField(
        max_length=30,
        choices=NivelAcesso.choices,
    )

    id_setor = models.ForeignKey(
        "sector.Sector",
        on_delete=models.PROTECT,
        db_column="id_setor",
        related_name="usuarios",
        null=True,
        blank=True,
    )

    primeiro_acesso = models.BooleanField(default=True)

    pergunta_seguranca = models.CharField(
        max_length=255,
        null=True,
        blank=True,
    )
    resposta_seguranca_hash = models.CharField(
        max_length=255,
        null=True,
        blank=True,
    )

    ativo = models.BooleanField(default=True)
    token_version = models.PositiveIntegerField(default=1)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "usuarios"
        ordering = ["nome", "id_usuario"]
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    nivel_acesso__in=[
                        NivelAcesso.SECRETARIO,
                        NivelAcesso.GESTOR,
                        NivelAcesso.COLABORADOR,
                    ]
                ),
                name="ck_usuarios_nivel_acesso_valido",
            ),
            models.CheckConstraint(
                condition=Q(nivel_acesso=NivelAcesso.SECRETARIO) | Q(id_setor__isnull=False),
                name="ck_usuarios_setor_obrigatorio_setoriais",
            ),
            models.CheckConstraint(
                condition=~Q(matricula=""),
                name="ck_usuarios_matricula_nao_vazia",
            ),
            models.CheckConstraint(
                condition=~Q(nome=""),
                name="ck_usuarios_nome_nao_vazio",
            ),
        ]
        indexes = [
            models.Index(fields=["id_setor", "ativo"], name="idx_usuarios_setor_ativo"),
        ]

    def __str__(self) -> str:
        return f"{self.nome} ({self.matricula})"

    @property
    def is_authenticated(self) -> bool:
        return bool(self.ativo)

    def clean(self) -> None:
        errors: dict[str, str] = {}
        self.matricula = (self.matricula or "").strip()
        self.nome = (self.nome or "").strip()
        if not self.matricula:
            errors["matricula"] = "A matrícula é obrigatória."
        if not self.nome:
            errors["nome"] = "O nome é obrigatório."
        if self.nivel_acesso not in NivelAcesso.values:
            errors["nivel_acesso"] = (
                "Nível de acesso inválido. Utilize Secretário, Gestor ou Colaborador."
            )
        elif self.nivel_acesso in {NivelAcesso.GESTOR, NivelAcesso.COLABORADOR} and not self.id_setor_id:
            errors["id_setor"] = "Gestores e colaboradores devem estar vinculados a um setor oficial."
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class SessaoUsuario(models.Model):
    """Registro persistido de sessões JWT para controle de rotação, logout e revogação imediata."""

    id_sessao = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    usuario = models.ForeignKey(
        Users,
        on_delete=models.CASCADE,
        related_name="sessoes",
        db_column="id_usuario",
    )
    jti_refresh = models.CharField(max_length=64, unique=True)
    token_version_emissao = models.PositiveIntegerField(default=1)
    revogada = models.BooleanField(default=False)
    motivo_revogacao = models.CharField(max_length=80, blank=True, default="")
    ip_origem = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True, default="")
    expira_em = models.DateTimeField()
    revogada_em = models.DateTimeField(null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "sessoes_usuario"
        ordering = ["-criado_em"]
        indexes = [
            models.Index(fields=["usuario", "revogada"], name="idx_sessao_usuario_revogada"),
            models.Index(fields=["expira_em"], name="idx_sessao_expira_em"),
        ]


class TokenRecuperacaoSenha(models.Model):
    """Autorização temporária de uso único e expiração curta para redefinição de senha (RF09)."""

    id_token = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    usuario = models.ForeignKey(
        Users,
        on_delete=models.CASCADE,
        related_name="tokens_recuperacao",
        db_column="id_usuario",
    )
    token_hash = models.CharField(max_length=64, unique=True)
    expira_em = models.DateTimeField()
    usado_em = models.DateTimeField(null=True, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "tokens_recuperacao_senha"
        ordering = ["-criado_em"]
        indexes = [
            models.Index(fields=["usuario", "usado_em"], name="idx_token_rec_usuario_usado"),
        ]


class ControleTentativaSeguranca(models.Model):
    """Controle multi-processo no PostgreSQL contra força bruta em login, alteração e recuperação."""

    chave = models.CharField(max_length=160, unique=True)
    tentativas = models.PositiveIntegerField(default=0)
    janela_inicio = models.DateTimeField()
    bloqueado_ate = models.DateTimeField(null=True, blank=True)
    nivel_bloqueio = models.PositiveSmallIntegerField(default=0)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "controle_tentativas_seguranca"
        indexes = [
            models.Index(fields=["bloqueado_ate"], name="idx_ctrl_tent_bloqueado"),
        ]


class AuditoriaSeguranca(models.Model):
    """Trilha atômica de auditoria de operações sensíveis de autenticação e usuários (Seção 22)."""

    id_evento = models.BigAutoField(primary_key=True)
    tipo_operacao = models.CharField(max_length=60)
    usuario_responsavel = models.ForeignKey(
        Users,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="eventos_seguranca_executados",
        db_column="id_usuario_responsavel",
    )
    usuario_afetado = models.ForeignKey(
        Users,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="eventos_seguranca_sofridos",
        db_column="id_usuario_afetado",
    )
    matricula_referencia = models.CharField(max_length=100, blank=True, default="")
    status = models.CharField(max_length=20)
    correlation_id = models.UUIDField(default=uuid.uuid4)
    ip_origem = models.GenericIPAddressField(null=True, blank=True)
    metadados = models.JSONField(default=dict, blank=True)
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "auditoria_seguranca"
        ordering = ["-criado_em", "-id_evento"]
        constraints = [
            models.CheckConstraint(
                condition=Q(status__in=["SUCESSO", "FALHA", "NEGADO", "BLOQUEADO"]),
                name="ck_audit_seg_status_valido",
            ),
            models.CheckConstraint(
                condition=~Q(tipo_operacao=""),
                name="ck_audit_seg_tipo_nao_vazio",
            ),
        ]
        indexes = [
            models.Index(fields=["tipo_operacao", "criado_em"], name="idx_audit_seg_tipo_data"),
            models.Index(fields=["usuario_responsavel", "criado_em"], name="idx_audit_seg_resp_data"),
        ]
