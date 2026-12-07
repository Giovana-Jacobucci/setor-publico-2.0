# Autenticação, Sessões, Recuperação de Senha e Segurança — SIGDEI

Este documento descreve a arquitetura e os controles de segurança implementados na **Parte 3** do **SIGDEI** (Departamento de Desenvolvimento Econômico de Iracemápolis/SP).

---

## 1. Visão Geral do Fluxo de Autenticação

- **Identificador de login:** `matricula` (normalizada via `strip().upper()`) + `senha` (nunca `username` genérico ou e-mail).
- **Hashing de senha:** PBKDF2-SHA256 do Django (`django.contrib.auth.hashers.make_password` / `check_password`).
- **Tokens:** JWT (`rest_framework_simplejwt`) com:
  - `access`: validade configurável via `JWT_ACCESS_TOKEN_MINUTES` (padrão `15` minutos);
  - `refresh`: validade configurável via `JWT_REFRESH_TOKEN_HOURS` (padrão `8` horas), com rotação automática (`ROTATE_REFRESH_TOKENS=True`);
  - claims customizadas: `matricula`, `nivel_acesso`, `id_setor`, `primeiro_acesso`, `token_version`, `session_id`, `jti`.
- **Autenticação customizada (`CustomJWTAuthentication`):**
  - valida assinatura, expiração e `user_id`;
  - exige `user.ativo == True`;
  - exige `token["token_version"] == user.token_version`, permitindo revogação imediata de todos os *access tokens* emitidos anteriormente em caso de logout global, troca de senha, redefinição de senha ou desativação/exclusão da conta.

---

## 2. Política de Senha (Composite Pattern)

Implementada em `sistema/backend/users/validators.py` por meio do padrão **Composite** (`PasswordRule`, `AllOfPasswordRules`):

1. Mínimo de 8 caracteres (`MinLengthRule`);
2. Ao menos 1 letra maiúscula (`UppercaseRule`);
3. Ao menos 1 letra minúscula (`LowercaseRule`);
4. Ao menos 1 dígito numérico (`DigitRule`);
5. Ao menos 1 caractere especial (`SpecialCharRule`);
6. Proibição de conter a `matricula` do usuário (`NoMatriculaOverlapRule`).

---

## 3. Gerenciamento de Sessões e Logout

A tabela `sessoes_usuario` (`SessaoUsuario`) mantém o controle de sessões no PostgreSQL:

- `jti_refresh` (único), `token_version_emissao`, `expira_em`, `revogada`, `revogada_em`, `motivo_revogacao`, `ip_origem`, `user_agent`.
- `POST /api/v1/token/refresh/` (`CustomTokenRefreshView`):
  - verifica se a sessão existe no banco, não foi revogada, não expirou e pertence a um usuário ativo com `token_version` compatível;
  - realiza rotação do `refresh` token, revogando o anterior (`ROTACAO_REFRESH`) e registrando o novo;
  - em caso de tentativa de reuso de `refresh` token já revogado, revoga todas as sessões ativas do usuário (`REUSO_REFRESH_DETECTADO`) e incrementa `token_version`.
- `POST /api/v1/logout/` (`LogoutView`):
  - revoga a sessão informada (ou todas as sessões ativas do usuário);
  - incrementa `token_version` quando todas as sessões são encerradas;
  - registra evento `LOGOUT` em `auditoria_seguranca`.

---

## 4. Primeiro Acesso Obrigatório

- Todo usuário criado por `Secretário` ou pelo comando `bootstrap_secretario` inicia com `primeiro_acesso = True`.
- A permissão global `IsFirstAccessCompleted` (registrada em `REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"]`) bloqueia qualquer endpoint de negócio enquanto `user.primeiro_acesso == True`.
- Os únicos endpoints liberados nessa etapa são:
  - `GET /api/v1/usuarios/me/`
  - `POST /api/v1/usuarios/primeiro-acesso/`
  - `POST /api/v1/logout/`
  - `POST /api/v1/token/refresh/`
- Em `POST /api/v1/usuarios/primeiro-acesso/`:
  - exige `nova_senha` forte (diferente da senha provisória atual);
  - exige `pergunta_seguranca` (mínimo 5 caracteres) e `resposta_seguranca` (mínimo 3 caracteres);
  - armazena a resposta normalizada (`strip().casefold()`) com hash (`make_password`);
  - atualiza `primeiro_acesso = False`, incrementa `token_version` e revoga sessões anteriores emitidas no estado provisório.

---

## 5. Recuperação de Senha em 3 Etapas

Fluxo implementado em `PasswordRecoveryFacade` (`users/services/password_recovery_service.py`) e `TokenRecuperacaoSenha` (`tokens_recuperacao_senha`):

1. `POST /api/v1/recuperar-senha/pergunta/`
   - recebe `matricula`;
   - retorna a `pergunta_seguranca` cadastrada para contas ativas com pergunta configurada (sem expor outros dados ou causar enumeração indevida).
2. `POST /api/v1/recuperar-senha/verificar/`
   - valida `matricula` + `resposta_seguranca` contra `resposta_seguranca_hash`;
   - aplica *rate limiting* persistido em `controle_tentativas_seguranca` (`LOGIN_MAX_ATTEMPTS` / `SECURITY_LOCKOUT_SECONDS`);
   - emite `reset_token` opaco de uso único com validade configurável (`PASSWORD_RESET_TOKEN_MINUTES`, padrão `15` min), armazenado apenas como hash SHA-256 em `tokens_recuperacao_senha`.
3. `POST /api/v1/recuperar-senha/redefinir/`
   - valida `matricula`, `reset_token` e `nova_senha`;
   - invalida tokens anteriores após o uso (`usado_em`);
   - atualiza a senha, incrementa `token_version` e revoga todas as sessões ativas.

---

## 6. Proteção Contra Força Bruta e Auditoria

- `ControleTentativaSeguranca` (`controle_tentativas_seguranca`): controla tentativas consecutivas de `LOGIN` e `RECUPERACAO_SENHA` por escopo (`matricula` e `ip`), aplicando bloqueio temporário (`429 Too Many Requests`).
- `AuditoriaSeguranca` (`auditoria_seguranca`): registra eventos sensíveis com `ator`, `alvo`, `evento`, `sucesso`, `ip_origem`, `user_agent` e `detalhes_json` sem armazenar senhas ou tokens em texto claro:
  - `LOGIN_SUCESSO`, `LOGIN_FALHA`, `LOGIN_BLOQUEADO`
  - `LOGOUT`, `TOKEN_REFRESH_REJEITADO`
  - `PRIMEIRO_ACESSO_CONCLUIDO`, `SENHA_ALTERADA`
  - `RECUPERACAO_VERIFICADA`, `RECUPERACAO_FALHA`, `RECUPERACAO_BLOQUEADA`, `SENHA_REDEFINIDA`
  - `USUARIO_CRIADO`, `USUARIO_ATUALIZADO`, `USUARIO_DESATIVADO`, `USUARIO_EXCLUIDO`
  - `ACESSO_PROCON_NEGADO`, `ESCOPO_SETOR_NEGADO`
