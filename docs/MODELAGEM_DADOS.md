# MODELAGEM DE DADOS OFICIAL — SIGDEI (PARTE 2: POSTGRESQL)

> **Status:** Implementada e validada em PostgreSQL 16 (`sigdei`)  
> **Escopo:** Entidades reais persistidas na Fundação Técnica (Parte 2), estritamente alinhadas a `Template_4_entrega_rev18-11.docx` e às decisões arquiteturais aprovadas.

---

## 1. Visão Geral e Princípios de Normalização

A modelagem relacional do SIGDEI encontra-se normalizada até a **Terceira Forma Normal (3FN)**:

1. **Cadastro Único de Empresa (`empresas`):** `razao_social` e `ramo_atividade` (`C10`) dependem exclusivamente do `cnpj` (chave natural única de 14 posições, numérica ou alfanumérica conforme `RNF19`). Não são duplicados na tabela `atendimentos` (`RN21`, `RN25`, `RN27`).
2. **Núcleo Comum Enxuto (`atendimentos`):** Armazena apenas os dados invariantes de cada evento produtivo (`data_atendimento`, `colaborador`, `setor`, `empresa`, `desfecho` e carimbos de auditoria temporal — `RF10`, `RF38`).
3. **Configuração Declarativa vs. Valores Tipados (`campos_setor` + `valores_campos_atendimento`):**
   - `campos_setor` armazena os metadados configuráveis por setor (`RF39`), incluindo condições declarativas de obrigatoriedade e regras de validação representadas pelo padrão **Composite** (sem `eval` nem SQL dinâmico).
   - `valores_campos_atendimento` armazena cada valor informado em **colunas fortemente tipadas por categoria** (`valor_texto`, `valor_inteiro`, `valor_decimal` `NUMERIC(14,2)`, `valor_data` `DATE`, `valor_booleano` `BOOLEAN`, `id_ocupacao_cbo` `FK`), garantindo integridade matemática e eficiência para as futuras Views SQL da Parte 5.
4. **Catálogo Controlado de Indicadores (`indicadores` + `configuracoes_indicadores_setor`):** Separa os metadados imutáveis do catálogo (`RF13`) da preferência visual de apresentação por setor (`RF11`, `RF12`), sem armazenar valores agregados digitados (`RN07`, `RN24`).

---

## 2. Entidades Implementadas, Responsabilidades e Relacionamentos

| Entidade Django | Tabela PostgreSQL | Chave Primária | Responsabilidade | Cardinalidades Principais |
| --- | --- | --- | --- | --- |
| `Sector` | `setores` | `id_setor` (`SERIAL`) | Representa exclusivamente os 4 setores oficiais (`BP`, `PAT`, `SEBRAE`, `PROCON`) e suas capacidades estruturais. | `1:N` com `usuarios`, `atendimentos`, `campos_setor`, `indicadores`, `configuracoes_indicadores_setor` |
| `Users` | `usuarios` | `id_usuario` (`SERIAL`) | Identidade, credenciais com hash `bcrypt`, frase de segurança e perfil único (`Secretário`, `Gestor` ou `Colaborador`). | `N:1` opcional com `setores` (nulo apenas para `Secretário`); `1:N` com `atendimentos` |
| `OcupacaoCBO` | `ocupacoes_cbo` | `id_ocupacao` (`SERIAL`) | Catálogo simplificado oficial da Classificação Brasileira de Ocupações usado pelo campo `PT03` do PAT. | `1:N` com `valores_campos_atendimento` |
| `Empresa` | `empresas` | `id` (`BIGSERIAL`) | Cadastro empresarial compartilhado entre setores, identificado por CNPJ normalizado de 14 caracteres (`RNF19`). | `1:N` com `atendimentos` |
| `Atendimento` | `atendimentos` | `id` (`BIGSERIAL`) | Registro individual, datado e rastreável de produção; única entrada de dados operacionais do sistema. | `N:1` obrigatório com `empresas`, `setores` e `usuarios`; `1:N` com `valores_campos_atendimento` |
| `CampoSetor` | `campos_setor` | `id_campo` (`SERIAL`) | Definição configurável dos campos específicos de cada setor (`BP01..12`, `PT01..11`, `SB01..09`, `PC01`). | `N:1` com `setores`; `1:N` com `valores_campos_atendimento` |
| `ValorCampoAtendimento` | `valores_campos_atendimento` | `id` (`BIGSERIAL`) | Valor específico fortemente tipado associado a um par único `(atendimento, campo)`. | `N:1` com `atendimentos` (`CASCADE`), `campos_setor` (`PROTECT`) e `ocupacoes_cbo` (`PROTECT` opcional) |
| `Indicador` | `indicadores` | `id_indicador` (`SERIAL`) | Catálogo oficial de indicadores setoriais (26) e cruzados (4: `IC-01`..`IC-04`), com referência controlada à view SQL. | `N:1` opcional com `setores` (`NULL` nos cruzados); `1:N` com `configuracoes_indicadores_setor` |
| `ConfiguracaoIndicadorSetor` | `configuracoes_indicadores_setor` | `id_configuracao` (`SERIAL`) | Seleção e ordenação dos indicadores exibidos no painel de cada setor (`BP`, `PAT`, `SEBRAE`). | `N:1` com `setores`, `indicadores` e `usuarios` (`SET_NULL`) |
| `AuditoriaConsultaIA` | `auditoria_consultas_ia` | `id_auditoria` (`BIGSERIAL`) | Trilha de auditoria preparada para registrar perguntas, respostas, views consultadas e latência do futuro Assistente GAFIA (`RF36`, `US29`). | `N:1` com `usuarios` (`PROTECT`) e opcional com `setores` (`PROTECT`) |

*(Nota: Estruturas planejadas para etapas posteriores — Views SQL oficiais de cálculo `vw_ind_*` — encontram-se registradas apenas por identificador controlado em `indicadores.view_origem` com `view_implementada = FALSE`, e serão criadas na Parte 5).*

---

## 3. Integridade Referencial e Constraints

### 3.1 Política de Exclusão (`on_delete`)
- **`PROTECT` (Preservação Histórica Estrita):** Aplicado em `Users.id_setor`, `Atendimento.empresa`, `Atendimento.setor`, `Atendimento.colaborador`, `CampoSetor.setor`, `ValorCampoAtendimento.campo`, `ValorCampoAtendimento.valor_cbo`, `Indicador.id_setor`, `ConfiguracaoIndicadorSetor.setor`, `ConfiguracaoIndicadorSetor.indicador` e `AuditoriaConsultaIA.usuario`. Impede que a exclusão acidental de um usuário, setor, empresa ou definição de campo destrua registros históricos ou altere indicadores retroativamente (`US06`).
- **`CASCADE` (Composição Estrita):** Aplicado exclusivamente em `ValorCampoAtendimento.atendimento`, pois os valores de campos específicos são parte intrínseca de um único atendimento.
- **`SET_NULL`:** Aplicado apenas em `ConfiguracaoIndicadorSetor.atualizado_por`, preservando a configuração visual do painel caso um usuário administrativo sem atendimentos seja removido.

### 3.2 Unicidades, Checks e Triggers PostgreSQL
- **Unicidades (`UNIQUE`):** `usuarios.matricula`, `empresas.cnpj`, `setores.codigo`, `ocupacoes_cbo.codigo`, `indicadores.codigo`, `campos_setor(id_setor, codigo)`, `valores_campos_atendimento(id_atendimento, id_campo)` e `configuracoes_indicadores_setor(id_setor, id_indicador)`.
- **Checks de Domínio (`CHECK`):**
  - `usuarios`: restringe `nivel_acesso` a `('Secretário', 'Gestor', 'Colaborador')` e exige `id_setor IS NOT NULL` para `Gestor` e `Colaborador`;
  - `setores`: restringe `codigo` a `('BP', 'PAT', 'SEBRAE', 'PROCON')` e impõe ao `PROCON` `escopo_reduzido=TRUE`, `possui_indicadores_proprios=FALSE`, `participa_fomento_cruzado=FALSE` e `requer_sigilo_cnpj=TRUE`;
  - `empresas`: valida regex `^[A-Z0-9]{12}[0-9]{2}$` (`RNF19`) e restringe `ramo_atividade` aos 14 valores oficiais (`C10`);
  - `atendimentos`: restringe `desfecho` aos 4 valores oficiais (`C11`);
  - `valores_campos_atendimento`: garante que **exatamente uma** das 6 colunas tipadas esteja preenchida (`ck_valor_campo_exatamente_uma_coluna`);
  - `indicadores`: exige `id_setor IS NULL` para `CRUZADO` e `NOT NULL` para `SETORIAL`, além de validar o formato seguro `^vw_ind_[a-z0-9_]{3,68}$` em `view_origem`.
- **Trigger Relacional PostgreSQL (`trg_enforce_valor_campo_mesmo_setor`):** Impede mesmo via SQL direto que um registro em `valores_campos_atendimento` associe um atendimento de um setor (ex.: `BP`) a um campo configurado de outro setor (ex.: `PT01`).
- **Limitação Documentada sobre Datas (`RN09`):** Em vez de usar `CHECK (data_atendimento <= CURRENT_DATE)` estático no DDL (que depende do fuso da sessão durante restaurações `pg_restore` ou viradas de meia-noite UTC vs `America/Sao_Paulo`), a proibição de datas futuras é validada de forma consistente com `timezone.localdate()` na camada de modelo/aplicação (`Atendimento.clean()`) e reforçada em trigger de inserção/alteração quando a data é modificada.

---

## 4. Preparação para Indicadores Cruzados (`IC-01` a `IC-04`) e Segregação do PROCON

1. **Rastreabilidade dos Cruzamentos (Seção 21):**
   - **Orientação SEBRAE:** identificável por `atendimentos` com `setor.codigo = 'SEBRAE'` e `data_atendimento` (`SB01` em `valores_campos_atendimento`).
   - **Crédito Liberado Banco do Povo:** identificável por `atendimentos` com `setor.codigo = 'BP'`, `BP01 = 'Liberada'` (`valor_texto`), valor aprovado/liberado em `BP03` (`valor_decimal` `NUMERIC(14,2)`) e data efetiva de liberação em `BP08` (`valor_data`).
   - **Vagas Abertas no PAT:** identificáveis por `atendimentos` com `setor.codigo = 'PAT'`, `PT01 = 'Captação de vaga'`, quantidade em `PT02` (`valor_inteiro`) e data de abertura em `PT10` (`valor_data`).
   - **Nota sobre Prevenção de Dupla Contagem (Parte 5):** Como o Banco do Povo registra eventos por etapa (`Proposta`, `Em análise`, `Aprovada`, `Liberada`), uma mesma operação de crédito que gere múltiplos atendimentos ao longo do tempo só deve ter `BP03`/`BP08` contabilizados nos registros cuja etapa `BP01 = 'Liberada'` (e, caso haja re-atendimento sobre a mesma proposta na mesma data `BP06`, a View SQL da Parte 5 agrupará por `(id_empresa, BP06)` quando aplicável para impedir dupla soma de crédito). Analogamente, no PAT, apenas eventos com `PT01 = 'Captação de vaga'` entram na soma de vagas abertas (`PT02`), nunca eventos subsequentes de `Encaminhamento a vaga`.
2. **Proteção e Segregação do PROCON (Seção 22):**
   - `setores.participa_fomento_cruzado = FALSE` e `requer_sigilo_cnpj = TRUE` no setor `PROCON` permitem excluir deterministicamente reclamações de qualquer cálculo de fomento (`RN28`) e filtrar registros do PROCON na origem para usuários externos (`RNF17`, `RN22`, `RF41`).
   - Uma empresa cadastrada inicialmente em atendimento do PROCON possui apenas dados neutros (`cnpj`, `razao_social`, `ramo_atividade`), sem qualquer flag na tabela `empresas` que denuncie ter sido originada por reclamação.

---

## 5. Tabelas e Campos Definitivamente Removidos

| Estrutura / Campo Removido | Motivo Oficial | Tratamento Aplicado |
| --- | --- | --- |
| Tabelas `projetos`, `tarefas` (app `projects`) | Escopo removido (Seção 5.1) | App removido de `INSTALLED_APPS`, URLs e código ativo |
| Tabela `oficios` (app `oficios`) | Escopo removido (Seção 5.2) | App removido de `INSTALLED_APPS`, URLs e código ativo |
| Tabela `atividades` (`sector.Atividade`) | Lançamento manual proibido (`RN24`, Seção 5.5) | Removida via migration `0006` (`DeleteModel`) |
| Tabela `historico_senhas` (`users.HistoricoSenhas`) | Reset administrativo substituído por `RN03` | Removida via migration `0004` (`DeleteModel`) |
| Coluna `usuarios.visao_estrategica` | `RN26` riscada; substituída por perfil `Secretário`/`Gestor` | Removida via migration `0004` (`RemoveField`) |
| Colunas `cep`, `bairro`, `numero`, `duracao` | Decisões definitivas de escopo (Seção 3 / 6.5) | `bairro` removido em `0005`; demais ausentes de toda a modelagem |
| Coluna `BP12` como booleano binário | Domínio oficial possui 3 valores (`Sim`, `Não`, `Não sabe`) | Modelado como `enumeracao` fechada preservando as 3 opções |
