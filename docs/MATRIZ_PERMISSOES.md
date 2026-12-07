# Matriz de Permissões, Segregação por Setor e Proteção do PROCON — SIGDEI

Este documento define as regras de autorização implementadas na camada de políticas (`sistema/backend/users/policies/`) e nas *permissions* DRF (`sistema/backend/users/permissions.py`), usando o padrão **Strategy** (`AuthorizationPolicy`).

---

## 1. Perfis Oficiais (RN02 / Escopo Definitivo)

O SIGDEI possui **exclusivamente 3 perfis de negócio**:

| Perfil (`nivel_acesso`) | Escopo de Setor | Política Aplicada |
|---|---|---|
| `Secretário` | Global (todos os 4 setores: `BP`, `PAT`, `SEBRAE`, `PROCON`) | `SecretaryPolicy` |
| `Gestor` | Setor de lotação (`user.id_setor`) | `ManagerPolicy` |
| `Colaborador` | Setor de lotação (`user.id_setor`) | `CollaboratorPolicy` |

> **Observações críticas de conformidade:**
> - Não existe perfil `Administrador` nem flag `visao_estrategica` (`RN26` removida).
> - Flags internas do Django (`is_superuser`, `is_staff`) **não** concedem permissões de negócio nos endpoints da API.
> - Usuários com `primeiro_acesso = True` ou `ativo = False` são bloqueados em todas as rotas de negócio.

---

## 2. Matriz Funcional por Perfil

| Ação / Recurso | `Secretário` | `Gestor` | `Colaborador` |
|---|---|---|---|
| Autenticação, Logout, 1º Acesso, Alterar própria senha | Sim | Sim | Sim |
| Consultar próprio perfil (`GET /usuarios/me/`) | Sim | Sim | Sim |
| Cadastrar usuário (`POST /usuarios/`) | Sim | Não (`403`) | Não (`403`) |
| Listar / Pesquisar / Filtrar usuários (`GET /usuarios/`) | Todos os setores | Apenas próprio setor (somente leitura) | Não (`403`) |
| Editar / Desativar / Excluir usuário (`PATCH`/`DELETE /usuarios/<id>/`) | Sim | Não (`403`) | Não (`403`) |
| Consultar setores (`GET /setores/`) | Todos os 4 setores | Apenas próprio setor | Apenas próprio setor |
| Consultar indicadores cruzados / correlações | Sim | Sim | Não (`403`) |
| Acessar Assistente de IA | Sim | Sim | Não (`403`) |
| Configurar catálogo de indicadores / metas | Sim | Não (`403`) | Não (`403`) |
| Acessar registros nominais do **PROCON** | Sim (`Secretário` ou lotado no `PROCON`) | Somente se lotado no `PROCON` | Somente se lotado no `PROCON` |

---

## 3. Segregação por Setor e Proteção do PROCON (RN03 / RN08 / RN14 / RN19)

Implementado em `users/policies/sector_scope.py` e `users/policies/procon_access.py`:

- **Regra geral:**
  - `Secretário` enxerga todos os setores (`get_authorized_sectors` retorna os 4 setores).
  - `Gestor` e `Colaborador` ficam restritos ao próprio `id_setor`.
  - Tentativa de acessar outro setor por ID resulta em `403 Forbidden` (sem IDOR).
- **Proteção específica do PROCON (`codigo = "PROCON"`):**
  - Somente `Secretário` ou usuário ativo lotado no setor `PROCON` (`id_setor.codigo == "PROCON"`) pode acessar dados nominais do PROCON (`can_access_procon_records`).
  - `Gestor` ou `Colaborador` de `BP`, `PAT` ou `SEBRAE` é explicitamente bloqueado ao tentar acessar registros do PROCON, com registro em `auditoria_seguranca` (`ACESSO_PROCON_NEGADO`).
  - Nos cruzamentos intersetoriais (Parte 5/6), `Gestor` de outros setores terá acesso apenas a indicadores agregados/consolidados, nunca a atendimentos nominais do PROCON.

---

## 4. Regras de Gestão de Usuários (`UserService`)

- `POST /api/v1/usuarios/`:
  - Apenas `Secretário`;
  - Valida matrícula única (normalizada em maiúsculas);
  - Valida senha forte pela política Composite;
  - Exige `id_setor` para `Gestor` e `Colaborador` (`Secretário` pode ter setor opcional/nulo);
  - Grava `primeiro_acesso = True`.
- `DELETE /api/v1/usuarios/<id>/`:
  - Impede autoexclusão/autodesativação (`Secretário` não pode excluir a própria conta);
  - Impede remover o último `Secretário` ativo do sistema;
  - Se o usuário possui atendimentos ou vínculos históricos protegidos (ou já interagiu), realiza **desativação lógica** (`ativo = False`, incremento de `token_version`, revogação de sessões); caso não possua vínculos protegidos, permite exclusão física com auditoria (`USUARIO_EXCLUIDO`).
