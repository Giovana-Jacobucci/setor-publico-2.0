import bcrypt
from rest_framework import serializers

from .models import NivelAcesso, Users
from .validators import normalize_matricula, validar_senha


class UsersSerializer(serializers.ModelSerializer):
    nome_setor = serializers.CharField(source="id_setor.nome", read_only=True)
    codigo_setor = serializers.CharField(source="id_setor.codigo", read_only=True)
    senha = serializers.CharField(write_only=True, required=False)

    class Meta:
        model = Users
        fields = [
            "id_usuario",
            "matricula",
            "nome",
            "funcao",
            "id_setor",
            "nome_setor",
            "codigo_setor",
            "nivel_acesso",
            "ativo",
            "senha",
            "primeiro_acesso",
        ]
        read_only_fields = [
            "id_usuario",
            "primeiro_acesso",
            "ativo",
        ]

    def validate_matricula(self, value):
        normalized = normalize_matricula(value)
        if not normalized:
            raise serializers.ValidationError("A matrícula é obrigatória.")
        qs = Users.objects.filter(matricula=normalized)
        if self.instance:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError("Já existe um usuário cadastrado com esta matrícula.")
        return normalized

    def validate_funcao(self, value):
        cleaned = str(value or "").strip()
        if self.instance is None and not cleaned:
            raise serializers.ValidationError("A função é obrigatória no cadastro de usuário.")
        return cleaned

    def validate_nivel_acesso(self, value):
        if value not in NivelAcesso.values:
            raise serializers.ValidationError(
                "Nível de acesso inválido. Utilize Secretário, Gestor ou Colaborador."
            )
        return value

    def validate_senha(self, value):
        validar_senha(value)
        return value

    def validate(self, attrs):
        # Bloqueia tentativa de atribuição de atributos internos/obsoletos no payload
        raw_input = getattr(self, "initial_data", {})
        if isinstance(raw_input, dict):
            forbidden = {"is_superuser", "is_staff", "visao_estrategica", "senha_hash", "token_version"} & set(
                raw_input.keys()
            )
            if forbidden:
                raise serializers.ValidationError(
                    {"error": f"Campos não permitidos na requisição: {', '.join(sorted(forbidden))}."}
                )

        nivel = attrs.get("nivel_acesso", getattr(self.instance, "nivel_acesso", None))
        setor = attrs.get("id_setor", getattr(self.instance, "id_setor", None))
        if nivel in {NivelAcesso.GESTOR, NivelAcesso.COLABORADOR} and setor is None:
            raise serializers.ValidationError(
                {"id_setor": "Gestores e colaboradores devem estar vinculados a um setor."}
            )
        return attrs

    def create(self, validated_data):
        senha = validated_data.pop("senha", None)
        if not senha:
            raise serializers.ValidationError({"senha": "A senha é obrigatória."})
        validar_senha(senha)
        validated_data["senha_hash"] = bcrypt.hashpw(
            senha.encode("utf-8"),
            bcrypt.gensalt(),
        ).decode("utf-8")
        validated_data["primeiro_acesso"] = True
        validated_data["ativo"] = True
        return Users.objects.create(**validated_data)

    def update(self, instance, validated_data):
        validated_data.pop("senha", None)
        for atributo, valor in validated_data.items():
            setattr(instance, atributo, valor)
        instance.save()
        return instance
