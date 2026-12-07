"""Modelagem oficial de dados do núcleo setorial do SIGDEI (Parte 2 — PostgreSQL)."""

from __future__ import annotations

from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Case, IntegerField, Q, Value, When
from django.utils import timezone

from .cnpj import normalize_cnpj, validate_cnpj
from .domain.catalog_definitions import OFFICIAL_DESFECHOS, OFFICIAL_RAMOS_ATIVIDADE
from .domain.indicator_contracts import (
    SAFE_VIEW_IDENTIFIER_RE,
    EscopoIndicador,
    TipoDadoIndicador,
    resolve_chart_type,
)
from .domain.validation_specs import parse_condition_spec, parse_validation_spec


class CodigoSetor(models.TextChoices):
    BP = "BP", "Banco do Povo"
    PAT = "PAT", "Posto de Atendimento ao Trabalhador"
    SEBRAE = "SEBRAE", "SEBRAE Aqui"
    PROCON = "PROCON", "PROCON"


class RamoAtividade(models.TextChoices):
    ALIMENTOS_BEBIDAS = "Comércio de alimentos e bebidas", "Comércio de alimentos e bebidas"
    ROUPAS_CALCADOS = "Comércio de roupas e calçados", "Comércio de roupas e calçados"
    VAREJO_GERAL = "Comércio varejista em geral", "Comércio varejista em geral"
    BELEZA_ESTETICA = "Beleza e estética", "Beleza e estética"
    SAUDE_BEM_ESTAR = "Saúde e bem-estar", "Saúde e bem-estar"
    EDUCACAO_CURSOS = "Educação e cursos", "Educação e cursos"
    TRANSPORTE_ENTREGAS = "Transporte e entregas", "Transporte e entregas"
    OFICINA_MANUTENCAO = "Oficina e manutenção", "Oficina e manutenção"
    CONSTRUCAO_REFORMAS = "Construção civil e reformas", "Construção civil e reformas"
    INDUSTRIA_PRODUCAO = "Indústria e produção", "Indústria e produção"
    TECNOLOGIA_INFORMATICA = "Tecnologia e informática", "Tecnologia e informática"
    SERVICOS_PROFISSIONAIS = (
        "Serviços profissionais e administrativos",
        "Serviços profissionais e administrativos",
    )
    AGROPECUARIA = "Agropecuária", "Agropecuária"
    OUTROS = "Outros", "Outros"


class DesfechoAtendimento(models.TextChoices):
    RESOLVIDO = "Resolvido", "Resolvido"
    ORIENTADO_OUTRO_SETOR = "Orientado a procurar outro setor", "Orientado a procurar outro setor"
    PENDENTE = "Pendente", "Pendente"
    NAO_ELEGIVEL = "Não elegível", "Não elegível"


class TipoDadoCampo(models.TextChoices):
    TEXTO = "texto", "Texto"
    INTEIRO = "inteiro", "Número inteiro"
    DECIMAL = "decimal", "Número decimal"
    MONETARIO = "monetario", "Valor monetário"
    DATA = "data", "Data"
    BOOLEANO = "booleano", "Booleano"
    ENUMERACAO = "enumeracao", "Enumeração"
    REFERENCIA_DOMINIO = "referencia_dominio", "Referência a domínio"


class Sector(models.Model):
    """Representa exclusivamente os quatro setores oficiais do Departamento (BP, PAT, SEBRAE, PROCON)."""

    id_setor = models.AutoField(primary_key=True)
    codigo = models.CharField(
        max_length=10,
        unique=True,
        choices=CodigoSetor.choices,
    )
    nome = models.CharField(max_length=255)
    ativo = models.BooleanField(default=True)

    # Metadados arquiteturais explícitos (LSP / RF37 / RN22 / RN28 / RNF17)
    escopo_reduzido = models.BooleanField(default=False)
    possui_indicadores_proprios = models.BooleanField(default=True)
    participa_fomento_cruzado = models.BooleanField(default=True)
    requer_sigilo_cnpj = models.BooleanField(default=False)

    class Meta:
        db_table = "setores"
        ordering = ["codigo"]
        constraints = [
            models.CheckConstraint(
                condition=Q(codigo__in=list(CodigoSetor.values)),
                name="ck_setores_codigo_oficial",
            ),
            models.CheckConstraint(
                condition=~Q(nome=""),
                name="ck_setores_nome_nao_vazio",
            ),
            models.CheckConstraint(
                condition=(
                    ~Q(codigo=CodigoSetor.PROCON)
                    | Q(
                        escopo_reduzido=True,
                        possui_indicadores_proprios=False,
                        participa_fomento_cruzado=False,
                        requer_sigilo_cnpj=True,
                    )
                ),
                name="ck_setores_procon_escopo_reduzido",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.nome} ({self.codigo})"

    def clean(self) -> None:
        errors: dict[str, str] = {}
        self.nome = (self.nome or "").strip()
        if not self.nome:
            errors["nome"] = "O nome do setor é obrigatório."
        if self.codigo not in CodigoSetor.values:
            errors["codigo"] = "Código de setor inválido. Utilize apenas BP, PAT, SEBRAE ou PROCON."
        if self.codigo == CodigoSetor.PROCON:
            if self.possui_indicadores_proprios or self.participa_fomento_cruzado or not self.requer_sigilo_cnpj or not self.escopo_reduzido:
                errors["codigo"] = (
                    "O setor PROCON possui escopo reduzido obrigatório: sem indicadores próprios, "
                    "fora dos cruzamentos de fomento e com sigilo de CNPJ ativo."
                )
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class OcupacaoCBO(models.Model):
    """Domínio auxiliar oficial da Classificação Brasileira de Ocupações simplificada (PT03)."""

    id_ocupacao = models.AutoField(primary_key=True)
    codigo = models.CharField(max_length=15, unique=True)
    titulo = models.CharField(max_length=200)
    familia = models.CharField(max_length=120, blank=True, default="")
    ativo = models.BooleanField(default=True)

    class Meta:
        db_table = "ocupacoes_cbo"
        ordering = ["titulo"]
        constraints = [
            models.CheckConstraint(condition=~Q(codigo=""), name="ck_cbo_codigo_nao_vazio"),
            models.CheckConstraint(condition=~Q(titulo=""), name="ck_cbo_titulo_nao_vazio"),
        ]

    def __str__(self) -> str:
        return f"{self.codigo} — {self.titulo}"


class Empresa(models.Model):
    """Cadastro único compartilhado de Empresa identificado por CNPJ numérico ou alfanumérico (RF29, RNF19)."""

    cnpj = models.CharField(max_length=14, unique=True, validators=[validate_cnpj])
    razao_social = models.CharField(max_length=255)
    ramo_atividade = models.CharField(max_length=80, choices=RamoAtividade.choices)
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "empresas"
        ordering = ["razao_social"]
        constraints = [
            models.CheckConstraint(
                condition=Q(cnpj__regex=r"^[A-Z0-9]{12}[0-9]{2}$"),
                name="ck_empresas_cnpj_formato_rnf19",
            ),
            models.CheckConstraint(
                condition=~Q(razao_social=""),
                name="ck_empresas_razao_social_nao_vazia",
            ),
            models.CheckConstraint(
                condition=Q(ramo_atividade__in=list(OFFICIAL_RAMOS_ATIVIDADE)),
                name="ck_empresas_ramo_atividade_oficial",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.razao_social} ({self.cnpj})"

    def clean_fields(self, exclude=None) -> None:
        if self.cnpj is not None:
            self.cnpj = normalize_cnpj(self.cnpj)
        super().clean_fields(exclude=exclude)

    def clean(self) -> None:
        self.cnpj = validate_cnpj(self.cnpj)
        self.razao_social = (self.razao_social or "").strip()
        if not self.razao_social:
            raise ValidationError({"razao_social": "Informe a razão social da empresa."})
        if self.ramo_atividade not in OFFICIAL_RAMOS_ATIVIDADE:
            raise ValidationError(
                {"ramo_atividade": "Selecione um ramo de atividade oficial do domínio vigente."}
            )

    def save(self, *args, **kwargs):
        self.cnpj = normalize_cnpj(self.cnpj)
        self.full_clean()
        return super().save(*args, **kwargs)


class Atendimento(models.Model):
    """Entidade central de produção do SIGDEI — núcleo comum idêntico nos quatro setores (RF10, RF38)."""

    data_atendimento = models.DateField()
    colaborador = models.ForeignKey(
        "users.Users",
        on_delete=models.PROTECT,
        related_name="atendimentos",
        db_column="id_colaborador",
    )
    setor = models.ForeignKey(
        Sector,
        on_delete=models.PROTECT,
        related_name="atendimentos",
        db_column="id_setor",
    )
    empresa = models.ForeignKey(
        Empresa,
        on_delete=models.PROTECT,
        related_name="atendimentos",
        db_column="id_empresa",
    )
    desfecho = models.CharField(
        max_length=60,
        choices=DesfechoAtendimento.choices,
    )
    chave_idempotencia = models.CharField(
        max_length=64,
        null=True,
        blank=True,
        unique=True,
    )
    criado_em = models.DateTimeField(auto_now_add=True)
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "atendimentos"
        ordering = ["data_atendimento", "pk"]
        constraints = [
            models.CheckConstraint(
                condition=Q(desfecho__in=list(OFFICIAL_DESFECHOS)),
                name="ck_atendimentos_desfecho_oficial",
            ),
        ]
        indexes = [
            models.Index(fields=["setor", "data_atendimento"], name="idx_atend_setor_data"),
            models.Index(fields=["empresa", "data_atendimento"], name="idx_atend_empresa_data"),
            models.Index(fields=["colaborador", "data_atendimento"], name="idx_atend_colab_data"),
            models.Index(fields=["data_atendimento"], name="idx_atend_data"),
        ]

    def __str__(self) -> str:
        return f"Atendimento #{self.pk} — {self.setor_id} — {self.data_atendimento}"

    def clean(self) -> None:
        errors: dict[str, str] = {}
        hoje = timezone.localdate()
        if self.data_atendimento and self.data_atendimento > hoje:
            errors["data_atendimento"] = "A data do atendimento não pode estar no futuro (RN09)."
        if self.desfecho not in OFFICIAL_DESFECHOS:
            errors["desfecho"] = "Desfecho inválido para o núcleo comum."
        if self.pk:
            original = (
                Atendimento.objects.filter(pk=self.pk)
                .values("empresa_id", "setor_id", "colaborador_id")
                .first()
            )
            if original and (
                original["empresa_id"] != self.empresa_id
                or original["setor_id"] != self.setor_id
                or original["colaborador_id"] != self.colaborador_id
            ):
                errors["setor"] = (
                    "Empresa, setor e colaborador de um atendimento registrado são imutáveis (RN23)."
                )
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class CampoSetor(models.Model):
    """Metadados configuráveis dos campos específicos de cada setor (RF39 + Composite)."""

    id_campo = models.AutoField(primary_key=True)
    setor = models.ForeignKey(
        Sector,
        on_delete=models.PROTECT,
        related_name="campos_configurados",
        db_column="id_setor",
    )
    codigo = models.CharField(max_length=20)
    nome = models.CharField(max_length=150)
    descricao = models.TextField(blank=True, default="")
    tipo_dado = models.CharField(max_length=25, choices=TipoDadoCampo.choices)
    obrigatorio = models.BooleanField(default=False)
    automatico = models.BooleanField(default=False)
    condicao_obrigatoria = models.JSONField(null=True, blank=True)
    validacao = models.JSONField(null=True, blank=True)
    dominio_valores = models.JSONField(null=True, blank=True)
    ordem = models.PositiveSmallIntegerField(default=1)
    ativo = models.BooleanField(default=True)

    class Meta:
        db_table = "campos_setor"
        ordering = ["setor", "ordem", "codigo"]
        constraints = [
            models.UniqueConstraint(
                fields=["setor", "codigo"],
                name="uq_campos_setor_setor_codigo",
            ),
            models.CheckConstraint(
                condition=Q(tipo_dado__in=list(TipoDadoCampo.values)),
                name="ck_campos_setor_tipo_dado_valido",
            ),
            models.CheckConstraint(
                condition=~Q(codigo="") & ~Q(nome=""),
                name="ck_campos_setor_codigo_nome_nao_vazios",
            ),
            models.CheckConstraint(
                condition=~(Q(obrigatorio=True) & Q(condicao_obrigatoria__isnull=False)),
                name="ck_campos_setor_obrigatorio_exclusivo",
            ),
        ]
        indexes = [
            models.Index(fields=["setor", "ativo", "ordem"], name="idx_campos_setor_ativo_ordem"),
        ]

    def __str__(self) -> str:
        return f"{self.codigo} — {self.nome}"

    def clean(self) -> None:
        errors: dict[str, str] = {}
        self.codigo = (self.codigo or "").strip().upper()
        self.nome = (self.nome or "").strip()

        if not self.codigo:
            errors["codigo"] = "Informe o código do campo."
        if not self.nome:
            errors["nome"] = "Informe o nome do campo."
        if self.tipo_dado not in TipoDadoCampo.values:
            errors["tipo_dado"] = "Tipo de dado inválido."

        if self.obrigatorio and self.condicao_obrigatoria is not None:
            errors["condicao_obrigatoria"] = (
                "Um campo incondicionalmente obrigatório não deve possuir condicao_obrigatoria."
            )

        if self.condicao_obrigatoria is not None:
            try:
                parse_condition_spec(self.condicao_obrigatoria)
            except ValidationError as exc:
                errors["condicao_obrigatoria"] = exc.message if hasattr(exc, "message") else str(exc)

        if self.validacao is not None:
            try:
                parse_validation_spec(self.validacao)
            except ValidationError as exc:
                errors["validacao"] = exc.message if hasattr(exc, "message") else str(exc)

        if self.tipo_dado == TipoDadoCampo.ENUMERACAO:
            if (
                not isinstance(self.dominio_valores, list)
                or not self.dominio_valores
                or any(not isinstance(item, str) or not item.strip() for item in self.dominio_valores)
            ):
                errors["dominio_valores"] = (
                    "Campos de enumeração exigem uma lista fechada não vazia de opções de texto."
                )
        elif self.tipo_dado == TipoDadoCampo.REFERENCIA_DOMINIO:
            if not isinstance(self.dominio_valores, dict) or self.dominio_valores.get("entidade") != "OcupacaoCBO":
                errors["dominio_valores"] = (
                    "Campos de referência a domínio devem indicar {'entidade': 'OcupacaoCBO'}."
                )
        elif self.dominio_valores is not None:
            errors["dominio_valores"] = "Apenas campos de enumeração ou referência a domínio aceitam dominio_valores."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class ValorCampoAtendimento(models.Model):
    """Armazenamento relacional fortemente tipado dos valores específicos por atendimento (Seção 17)."""

    atendimento = models.ForeignKey(
        Atendimento,
        on_delete=models.CASCADE,
        related_name="valores_campos",
        db_column="id_atendimento",
    )
    campo = models.ForeignKey(
        CampoSetor,
        on_delete=models.PROTECT,
        related_name="valores_registrados",
        db_column="id_campo",
    )

    valor_texto = models.TextField(null=True, blank=True)
    valor_inteiro = models.IntegerField(null=True, blank=True)
    valor_decimal = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    valor_data = models.DateField(null=True, blank=True)
    valor_booleano = models.BooleanField(null=True, blank=True)
    valor_cbo = models.ForeignKey(
        OcupacaoCBO,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="valores_atendimento",
        db_column="id_ocupacao_cbo",
    )

    class Meta:
        db_table = "valores_campos_atendimento"
        constraints = [
            models.UniqueConstraint(
                fields=["atendimento", "campo"],
                name="uq_valor_campo_atendimento_unico",
            ),
            models.CheckConstraint(
                condition=(
                    Q(
                        valor_texto__isnull=False,
                        valor_inteiro__isnull=True,
                        valor_decimal__isnull=True,
                        valor_data__isnull=True,
                        valor_booleano__isnull=True,
                        valor_cbo__isnull=True,
                    )
                    | Q(
                        valor_texto__isnull=True,
                        valor_inteiro__isnull=False,
                        valor_decimal__isnull=True,
                        valor_data__isnull=True,
                        valor_booleano__isnull=True,
                        valor_cbo__isnull=True,
                    )
                    | Q(
                        valor_texto__isnull=True,
                        valor_inteiro__isnull=True,
                        valor_decimal__isnull=False,
                        valor_data__isnull=True,
                        valor_booleano__isnull=True,
                        valor_cbo__isnull=True,
                    )
                    | Q(
                        valor_texto__isnull=True,
                        valor_inteiro__isnull=True,
                        valor_decimal__isnull=True,
                        valor_data__isnull=False,
                        valor_booleano__isnull=True,
                        valor_cbo__isnull=True,
                    )
                    | Q(
                        valor_texto__isnull=True,
                        valor_inteiro__isnull=True,
                        valor_decimal__isnull=True,
                        valor_data__isnull=True,
                        valor_booleano__isnull=False,
                        valor_cbo__isnull=True,
                    )
                    | Q(
                        valor_texto__isnull=True,
                        valor_inteiro__isnull=True,
                        valor_decimal__isnull=True,
                        valor_data__isnull=True,
                        valor_booleano__isnull=True,
                        valor_cbo__isnull=False,
                    )
                ),
                name="ck_valor_campo_exatamente_uma_coluna",
            ),
        ]
        indexes = [
            models.Index(fields=["campo", "valor_data"], name="idx_valcampo_campo_data"),
            models.Index(fields=["campo", "valor_texto"], name="idx_valcampo_campo_texto"),
            models.Index(fields=["campo", "valor_decimal"], name="idx_valcampo_campo_decimal"),
        ]

    EXPECTED_COLUMN_BY_TYPE = {
        TipoDadoCampo.TEXTO: "valor_texto",
        TipoDadoCampo.ENUMERACAO: "valor_texto",
        TipoDadoCampo.INTEIRO: "valor_inteiro",
        TipoDadoCampo.DECIMAL: "valor_decimal",
        TipoDadoCampo.MONETARIO: "valor_decimal",
        TipoDadoCampo.DATA: "valor_data",
        TipoDadoCampo.BOOLEANO: "valor_booleano",
        TipoDadoCampo.REFERENCIA_DOMINIO: "valor_cbo",
    }

    ALL_VALUE_COLUMNS = (
        "valor_texto",
        "valor_inteiro",
        "valor_decimal",
        "valor_data",
        "valor_booleano",
        "valor_cbo",
    )

    def __str__(self) -> str:
        return f"Atendimento #{self.atendimento_id} · {self.campo_id}"

    @property
    def valor_nativo(self):
        col = self.EXPECTED_COLUMN_BY_TYPE.get(self.campo.tipo_dado)
        return getattr(self, col) if col else None

    def clean(self) -> None:
        errors: dict[str, str] = {}
        if self.atendimento_id and self.campo_id:
            if self.atendimento.setor_id != self.campo.setor_id:
                errors["campo"] = (
                    "O campo específico informado não pertence ao mesmo setor do atendimento."
                )

        if self.campo_id:
            expected_col = self.EXPECTED_COLUMN_BY_TYPE[self.campo.tipo_dado]
            expected_val = getattr(self, f"{expected_col}_id" if expected_col == "valor_cbo" else expected_col)
            other_populated = [
                col
                for col in self.ALL_VALUE_COLUMNS
                if col != expected_col
                and getattr(self, f"{col}_id" if col == "valor_cbo" else col) is not None
            ]
            if expected_val is None:
                errors[expected_col] = (
                    f"O campo {self.campo.codigo} ({self.campo.tipo_dado}) exige preenchimento em '{expected_col}'."
                )
            if other_populated:
                errors["campo"] = (
                    f"Colunas incompatíveis preenchidas para o tipo {self.campo.tipo_dado}: {other_populated}."
                )
            if (
                expected_col == "valor_texto"
                and self.valor_texto is not None
                and self.campo.tipo_dado == TipoDadoCampo.ENUMERACAO
            ):
                opcoes = self.campo.dominio_valores or []
                if self.valor_texto not in opcoes:
                    errors["valor_texto"] = (
                        f"Valor {self.valor_texto!r} fora do domínio permitido para {self.campo.codigo}."
                    )
            if expected_col == "valor_texto" and self.valor_texto == "":
                errors["valor_texto"] = "Texto vazio não é permitido; omita o valor opcional se não aplicável."

        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class Indicador(models.Model):
    """Catálogo oficial de indicadores setoriais e cruzados (RF13, RN07, RN24)."""

    id_indicador = models.AutoField(primary_key=True)
    codigo = models.CharField(max_length=20, unique=True)
    nome = models.CharField(max_length=255)
    id_setor = models.ForeignKey(
        Sector,
        on_delete=models.PROTECT,
        db_column="id_setor",
        related_name="indicadores",
        null=True,
        blank=True,
    )
    escopo = models.CharField(
        max_length=20,
        choices=EscopoIndicador.choices,
        default=EscopoIndicador.SETORIAL,
    )
    tipo_dado = models.CharField(max_length=25, choices=TipoDadoIndicador.choices)
    unidade = models.CharField(max_length=50)
    formula_descricao = models.TextField()
    view_origem = models.CharField(max_length=80)
    view_implementada = models.BooleanField(default=False)
    ativo = models.BooleanField(default=True)

    class Meta:
        db_table = "indicadores"
        ordering = ["codigo"]
        constraints = [
            models.CheckConstraint(
                condition=Q(tipo_dado__in=list(TipoDadoIndicador.values)),
                name="ck_indicadores_tipo_dado_oficial",
            ),
            models.CheckConstraint(
                condition=(
                    (Q(escopo=EscopoIndicador.CRUZADO) & Q(id_setor__isnull=True))
                    | (Q(escopo=EscopoIndicador.SETORIAL) & Q(id_setor__isnull=False))
                ),
                name="ck_indicadores_escopo_setor_consistente",
            ),
            models.CheckConstraint(
                condition=Q(view_origem__regex=r"^vw_ind_[a-z0-9_]{3,68}$"),
                name="ck_indicadores_view_origem_controlada",
            ),
            models.CheckConstraint(
                condition=~Q(codigo="") & ~Q(nome="") & ~Q(formula_descricao=""),
                name="ck_indicadores_campos_obrigatorios_nao_vazios",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.codigo} — {self.nome}"

    @property
    def tipo_grafico(self) -> str:
        return resolve_chart_type(self.tipo_dado)

    def clean(self) -> None:
        errors: dict[str, str] = {}
        self.codigo = (self.codigo or "").strip().upper()
        self.nome = (self.nome or "").strip()
        self.view_origem = (self.view_origem or "").strip()

        if self.tipo_dado not in TipoDadoIndicador.values:
            errors["tipo_dado"] = "Tipo de dado inválido para o catálogo oficial (RF13)."
        if self.escopo == EscopoIndicador.CRUZADO and self.id_setor_id is not None:
            errors["id_setor"] = "Indicadores cruzados não devem estar presos a um único setor."
        if self.escopo == EscopoIndicador.SETORIAL:
            if self.id_setor_id is None:
                errors["id_setor"] = "Indicadores setoriais exigem vínculo com o respectivo setor."
            elif not self.id_setor.possui_indicadores_proprios:
                errors["id_setor"] = (
                    f"O setor {self.id_setor.nome} não possui indicadores setoriais próprios no escopo vigente."
                )
        if not SAFE_VIEW_IDENTIFIER_RE.fullmatch(self.view_origem):
            errors["view_origem"] = (
                "Identificador de view inválido. Deve seguir o padrão controlado 'vw_ind_<nome>'."
            )
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class ConfiguracaoIndicadorSetor(models.Model):
    """Seleção de quais indicadores setoriais do catálogo aparecem no dashboard de cada setor (RF11, RF12)."""

    id_configuracao = models.AutoField(primary_key=True)
    setor = models.ForeignKey(
        Sector,
        on_delete=models.PROTECT,
        related_name="configuracoes_indicadores",
        db_column="id_setor",
    )
    indicador = models.ForeignKey(
        Indicador,
        on_delete=models.PROTECT,
        related_name="configuracoes_setor",
        db_column="id_indicador",
    )
    exibir = models.BooleanField(default=True)
    ordem = models.PositiveSmallIntegerField(default=1)
    atualizado_por = models.ForeignKey(
        "users.Users",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="configuracoes_painel_atualizadas",
        db_column="id_usuario_atualizacao",
    )
    atualizado_em = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "configuracoes_indicadores_setor"
        ordering = ["setor", "ordem", "id_configuracao"]
        constraints = [
            models.UniqueConstraint(
                fields=["setor", "indicador"],
                name="uq_config_indicador_por_setor",
            ),
        ]
        indexes = [
            models.Index(fields=["setor", "exibir", "ordem"], name="idx_cfgind_setor_exibir_ordem"),
        ]

    def __str__(self) -> str:
        return f"{self.setor.codigo} · {self.indicador.codigo} (exibir={self.exibir})"

    def clean(self) -> None:
        errors: dict[str, str] = {}
        if self.setor_id and not self.setor.possui_indicadores_proprios:
            errors["setor"] = "Este setor não possui painel de indicadores setoriais próprios."
        if self.setor_id and self.indicador_id:
            if self.indicador.id_setor_id != self.setor_id:
                errors["indicador"] = (
                    "A configuração setorial só aceita indicadores pertencentes ao mesmo setor."
                )
        if errors:
            raise ValidationError(errors)

    def save(self, *args, **kwargs):
        self.full_clean()
        return super().save(*args, **kwargs)


class AuditoriaConsultaIA(models.Model):
    """Estrutura de persistência de auditoria para futuras consultas do Assistente GAFIA (RF36, US29)."""

    id_auditoria = models.BigAutoField(primary_key=True)
    usuario = models.ForeignKey(
        "users.Users",
        on_delete=models.PROTECT,
        related_name="consultas_ia",
        db_column="id_usuario",
    )
    setor_contexto = models.ForeignKey(
        Sector,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="auditorias_ia",
        db_column="id_setor_contexto",
    )
    pergunta = models.TextField()
    resposta = models.TextField(blank=True, default="")
    periodo_inicio = models.DateField(null=True, blank=True)
    periodo_fim = models.DateField(null=True, blank=True)
    views_consultadas = models.JSONField(default=list, blank=True)
    modelo_roteador = models.CharField(max_length=80, blank=True, default="")
    modelo_resposta = models.CharField(max_length=80, blank=True, default="")
    latencia_ms = models.PositiveIntegerField(null=True, blank=True)
    sucesso = models.BooleanField(default=True)
    erro_detalhe = models.CharField(max_length=255, blank=True, default="")
    criado_em = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "auditoria_consultas_ia"
        ordering = ["-criado_em", "-id_auditoria"]
        constraints = [
            models.CheckConstraint(
                condition=~Q(pergunta=""),
                name="ck_auditoria_ia_pergunta_nao_vazia",
            ),
            models.CheckConstraint(
                condition=(
                    Q(periodo_inicio__isnull=True)
                    | Q(periodo_fim__isnull=True)
                    | Q(periodo_inicio__lte=models.F("periodo_fim"))
                ),
                name="ck_auditoria_ia_periodo_consistente",
            ),
        ]
        indexes = [
            models.Index(fields=["usuario", "criado_em"], name="idx_audit_ia_usuario_data"),
        ]

    def __str__(self) -> str:
        return f"Auditoria IA #{self.id_auditoria} — Usuário {self.usuario_id}"
