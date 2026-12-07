# DICIONÁRIO DE DADOS — SIGDEI (POSTGRESQL 16)

> **Banco Oficial:** PostgreSQL (`sigdei`)  
> **Escopo:** Documenta exclusivamente as **10 tabelas de negócio efetivamente implementadas** nas migrations da Parte 2 (além das tabelas internas padrão do framework Django: `django_migrations`, `django_content_type`, `django_session`, `auth_*`).

---

## 1. Tabela `setores` (`sector.Sector`)
- **Finalidade:** Cadastro fechado dos quatro setores oficiais do Departamento e suas regras estruturais de escopo.
- **Requisitos Associados:** `RF01`, `RF10`, `RF37`, `RF38`, `RN22`, `RN28`, `RNF17`.

| Coluna | Tipo PostgreSQL | Tipo Django | Obrig. | Padrão | Constraints / Relacionamentos |
| --- | --- | --- | --- | --- | --- |
| `id_setor` | `integer` (`SERIAL`) | `AutoField` | Sim | sequência | `PK` |
| `codigo` | `varchar(10)` | `CharField` | Sim | — | `UNIQUE`, `CHECK IN ('BP','PAT','SEBRAE','PROCON')` |
| `nome` | `varchar(255)` | `CharField` | Sim | — | `CHECK (nome <> '')` |
| `ativo` | `boolean` | `BooleanField` | Sim | `true` | — |
| `escopo_reduzido` | `boolean` | `BooleanField` | Sim | `false` | `CHECK` obrigatório `true` quando `codigo='PROCON'` |
| `possui_indicadores_proprios` | `boolean` | `BooleanField` | Sim | `true` | `CHECK` obrigatório `false` quando `codigo='PROCON'` |
| `participa_fomento_cruzado` | `boolean` | `BooleanField` | Sim | `true` | `CHECK` obrigatório `false` quando `codigo='PROCON'` |
| `requer_sigilo_cnpj` | `boolean` | `BooleanField` | Sim | `false` | `CHECK` obrigatório `true` quando `codigo='PROCON'` |

---

## 2. Tabela `usuarios` (`users.Users`)
- **Finalidade:** Armazena os usuários autenticáveis do SIGDEI, seu perfil único de acesso e dados criptografados de autenticação e frase de segurança.
- **Requisitos Associados:** `RF01`–`RF09`, `RF28`, `RNF01`, `RNF02`, `RNF10`, `RN01`–`RN06`, `RN08`, `US01`–`US06`.

| Coluna | Tipo PostgreSQL | Tipo Django | Obrig. | Padrão | Constraints / Relacionamentos |
| --- | --- | --- | --- | --- | --- |
| `id_usuario` | `integer` (`SERIAL`) | `AutoField` | Sim | sequência | `PK` |
| `matricula` | `varchar(100)` | `CharField` | Sim | — | `UNIQUE`, `CHECK (matricula <> '')` |
| `nome` | `varchar(255)` | `CharField` | Sim | — | `CHECK (nome <> '')` |
| `senha_hash` | `varchar(255)` | `CharField` | Sim | — | Hash `bcrypt` (`RNF02`) |
| `funcao` | `varchar(255)` | `CharField` | Não | `NULL` | Cargo/função administrativa |
| `nivel_acesso` | `varchar(30)` | `CharField` | Sim | — | `CHECK IN ('Secretário','Gestor','Colaborador')` (`RN05`) |
| `id_setor` | `integer` | `ForeignKey` | Cond. | `NULL` | `FK -> setores(id_setor) ON DELETE PROTECT`; obrigatório para `Gestor` e `Colaborador` |
| `primeiro_acesso` | `boolean` | `BooleanField` | Sim | `true` | — |
| `pergunta_seguranca` | `varchar(255)` | `CharField` | Não | `NULL` | Definida no 1º acesso (`RF09`) |
| `resposta_seguranca_hash` | `varchar(255)` | `CharField` | Não | `NULL` | Hash `bcrypt` da resposta normalizada |
| `ativo` | `boolean` | `BooleanField` | Sim | `true` | Suporta inativação preservando autoria (`US06`); índice composto `(id_setor, ativo)` |
| `criado_em` | `timestamptz` | `DateTimeField` | Sim | `now()` | Auditoria temporal |
| `atualizado_em` | `timestamptz` | `DateTimeField` | Sim | `now()` | Auditoria temporal |

---

## 3. Tabela `ocupacoes_cbo` (`sector.OcupacaoCBO`)
- **Finalidade:** Lista simplificada de ocupações da CBO utilizada pelos registros de vagas e encaminhamentos do PAT (`PT03`, `PT-I6`).
- **Requisitos Associados:** `RF39`, `PT03`, `PT-I6`.

| Coluna | Tipo PostgreSQL | Tipo Django | Obrig. | Padrão | Constraints / Relacionamentos |
| --- | --- | --- | --- | --- | --- |
| `id_ocupacao` | `integer` (`SERIAL`) | `AutoField` | Sim | sequência | `PK` |
| `codigo` | `varchar(15)` | `CharField` | Sim | — | `UNIQUE`, `CHECK (codigo <> '')` (ex.: `'5211-10'`) |
| `titulo` | `varchar(200)` | `CharField` | Sim | — | `CHECK (titulo <> '')` |
| `familia` | `varchar(120)` | `CharField` | Sim | `''` | Agrupamento ocupacional |
| `ativo` | `boolean` | `BooleanField` | Sim | `true` | — |

---

## 4. Tabela `empresas` (`sector.Empresa`)
- **Finalidade:** Cadastro empresarial único compartilhado por todos os setores, identificado pelo CNPJ numérico ou alfanumérico.
- **Requisitos Associados:** `RF29`, `RF30`, `RF31`, `RF41`, `RNF19`, `RN21`, `RN25`, `RN27`.

| Coluna | Tipo PostgreSQL | Tipo Django | Obrig. | Padrão | Constraints / Relacionamentos |
| --- | --- | --- | --- | --- | --- |
| `id` | `bigint` (`BIGSERIAL`) | `BigAutoField` | Sim | sequência | `PK` |
| `cnpj` | `varchar(14)` | `CharField` | Sim | — | `UNIQUE`, `CHECK (cnpj ~ '^[A-Z0-9]{12}[0-9]{2}$')` + DV módulo 11 |
| `razao_social` | `varchar(255)` | `CharField` | Sim | — | `CHECK (razao_social <> '')` |
| `ramo_atividade` | `varchar(80)` | `CharField` | Sim | — | `CHECK IN (<14 ramos oficiais C10>)` |
| `criado_em` | `timestamptz` | `DateTimeField` | Sim | `now()` | — |
| `atualizado_em` | `timestamptz` | `DateTimeField` | Sim | `now()` | — |

---

## 5. Tabela `atendimentos` (`sector.Atendimento`)
- **Finalidade:** Registro transacional individual do núcleo comum de atendimentos dos quatro setores.
- **Requisitos Associados:** `RF10`, `RF37`, `RF38`, `RF40`, `RF41`, `RN09`, `RN23`, `RN24`, `RN27`.

| Coluna | Tipo PostgreSQL | Tipo Django | Obrig. | Padrão | Constraints / Relacionamentos |
| --- | --- | --- | --- | --- | --- |
| `id` | `bigint` (`BIGSERIAL`) | `BigAutoField` | Sim | sequência | `PK` |
| `data_atendimento` | `date` | `DateField` | Sim | — | `<= data_atual` (`RN09`); índices `(id_setor, data_atendimento)`, `(id_empresa, data_atendimento)`, `(id_colaborador, data_atendimento)`, `(data_atendimento)` |
| `id_colaborador` | `integer` | `ForeignKey` | Sim | — | `FK -> usuarios(id_usuario) ON DELETE PROTECT` (`RN23`) |
| `id_setor` | `integer` | `ForeignKey` | Sim | — | `FK -> setores(id_setor) ON DELETE PROTECT` (`RN23`) |
| `id_empresa` | `bigint` | `ForeignKey` | Sim | — | `FK -> empresas(id) ON DELETE PROTECT` (`RN27`) |
| `desfecho` | `varchar(60)` | `CharField` | Sim | — | `CHECK IN ('Resolvido','Orientado a procurar outro setor','Pendente','Não elegível')` |
| `criado_em` | `timestamptz` | `DateTimeField` | Sim | `now()` | — |
| `atualizado_em` | `timestamptz` | `DateTimeField` | Sim | `now()` | — |

---

## 6. Tabela `campos_setor` (`sector.CampoSetor`)
- **Finalidade:** Armazena por configuração os campos específicos de cada setor, seus domínios e suas regras declarativas de obrigatoriedade e validação (**Composite**).
- **Requisitos Associados:** `RF39`, `RNF18`, `US13`.

| Coluna | Tipo PostgreSQL | Tipo Django | Obrig. | Padrão | Constraints / Relacionamentos |
| --- | --- | --- | --- | --- | --- |
| `id_campo` | `integer` (`SERIAL`) | `AutoField` | Sim | sequência | `PK` |
| `id_setor` | `integer` | `ForeignKey` | Sim | — | `FK -> setores(id_setor) ON DELETE PROTECT` |
| `codigo` | `varchar(20)` | `CharField` | Sim | — | `UNIQUE (id_setor, codigo)` (ex.: `'BP01'`, `'PT03'`, `'SB06'`, `'PC01'`) |
| `nome` | `varchar(150)` | `CharField` | Sim | — | `CHECK (nome <> '')` |
| `descricao` | `text` | `TextField` | Sim | `''` | Observação complementar opcional |
| `tipo_dado` | `varchar(25)` | `CharField` | Sim | — | `CHECK IN ('texto','inteiro','decimal','monetario','data','booleano','enumeracao','referencia_dominio')` |
| `obrigatorio` | `boolean` | `BooleanField` | Sim | `false` | Mutuamente exclusivo com `condicao_obrigatoria IS NOT NULL` |
| `automatico` | `boolean` | `BooleanField` | Sim | `false` | `true` para campos calculados automaticamente (ex.: `SB09`) |
| `condicao_obrigatoria` | `jsonb` | `JSONField` | Não | `NULL` | Árvore declarativa **Composite** validada (`all`/`any`/folhas) |
| `validacao` | `jsonb` | `JSONField` | Não | `NULL` | Regras declarativas **Composite** (`gt`, `gte`, `lte_field`, etc.) |
| `dominio_valores` | `jsonb` | `JSONField` | Não | `NULL` | Lista JSON de opções (`enumeracao`) ou referência de entidade (`referencia_dominio`) |
| `ordem` | `smallint` | `PositiveSmallIntegerField` | Sim | `1` | Índice `(id_setor, ativo, ordem)` |
| `ativo` | `boolean` | `BooleanField` | Sim | `true` | — |

---

## 7. Tabela `valores_campos_atendimento` (`sector.ValorCampoAtendimento`)
- **Finalidade:** Armazena os valores específicos preenchidos em cada atendimento usando colunas tipadas nativas do PostgreSQL.
- **Requisitos Associados:** `RF10`, `RF39`, `RF40`, `US13`, `US15`.

| Coluna | Tipo PostgreSQL | Tipo Django | Obrig. | Padrão | Constraints / Relacionamentos |
| --- | --- | --- | --- | --- | --- |
| `id` | `bigint` (`BIGSERIAL`) | `BigAutoField` | Sim | sequência | `PK` |
| `id_atendimento` | `bigint` | `ForeignKey` | Sim | — | `FK -> atendimentos(id) ON DELETE CASCADE`; `UNIQUE (id_atendimento, id_campo)` |
| `id_campo` | `integer` | `ForeignKey` | Sim | — | `FK -> campos_setor(id_campo) ON DELETE PROTECT` + Trigger de correspondência de setor |
| `valor_texto` | `text` | `TextField` | Cond. | `NULL` | Preenchido para `texto` e `enumeracao`; índice `(id_campo, valor_texto)` |
| `valor_inteiro` | `integer` | `IntegerField` | Cond. | `NULL` | Preenchido para `inteiro` |
| `valor_decimal` | `numeric(14,2)` | `DecimalField` | Cond. | `NULL` | Preenchido para `monetario` e `decimal`; índice `(id_campo, valor_decimal)` |
| `valor_data` | `date` | `DateField` | Cond. | `NULL` | Preenchido para `data`; índice `(id_campo, valor_data)` |
| `valor_booleano` | `boolean` | `BooleanField` | Cond. | `NULL` | Preenchido para `booleano` |
| `id_ocupacao_cbo` | `integer` | `ForeignKey` | Cond. | `NULL` | `FK -> ocupacoes_cbo(id_ocupacao) ON DELETE PROTECT` (`referencia_dominio`); `CHECK` exige exatamente 1 das 6 colunas não nula |

---

## 8. Tabela `indicadores` (`sector.Indicador`)
- **Finalidade:** Catálogo controlado dos 30 indicadores oficiais (`BP-I1..9`, `PT-I1..9`, `SB-I1..8` e `IC-01..04`).
- **Requisitos Associados:** `RF13`, `RF16`–`RF19`, `RF33`, `RF34`, `RF40`, `RNF11`, `RN07`, `RN10`–`RN13`, `RN24`.

| Coluna | Tipo PostgreSQL | Tipo Django | Obrig. | Padrão | Constraints / Relacionamentos |
| --- | --- | --- | --- | --- | --- |
| `id_indicador` | `integer` (`SERIAL`) | `AutoField` | Sim | sequência | `PK` |
| `codigo` | `varchar(20)` | `CharField` | Sim | — | `UNIQUE` (ex.: `'BP-I1'`, `'IC-01'`) |
| `nome` | `varchar(255)` | `CharField` | Sim | — | `CHECK (nome <> '')` |
| `id_setor` | `integer` | `ForeignKey` | Cond. | `NULL` | `FK -> setores(id_setor) ON DELETE PROTECT`; `NULL` se `escopo='CRUZADO'`, `NOT NULL` se `SETORIAL` |
| `escopo` | `varchar(20)` | `CharField` | Sim | `'SETORIAL'` | `CHECK IN ('SETORIAL','CRUZADO')` |
| `tipo_dado` | `varchar(25)` | `CharField` | Sim | — | `CHECK IN ('numero','tempo_minutos','tempo_dias','porcentagem')` |
| `unidade` | `varchar(50)` | `CharField` | Sim | — | Ex.: `'R$'`, `'dias'`, `'min'`, `'%'`, `'vagas'` |
| `formula_descricao` | `text` | `TextField` | Sim | — | Descrição documental controlada (jamais executada como SQL) |
| `view_origem` | `varchar(80)` | `CharField` | Sim | — | `CHECK (view_origem ~ '^vw_ind_[a-z0-9_]{3,68}$')` |
| `view_implementada` | `boolean` | `BooleanField` | Sim | `false` | Estado real de preparação até a criação das Views na Parte 5 |
| `ativo` | `boolean` | `BooleanField` | Sim | `true` | — |

---

## 9. Tabela `configuracoes_indicadores_setor` (`sector.ConfiguracaoIndicadorSetor`)
- **Finalidade:** Registra quais indicadores setoriais estão habilitados para apresentação no dashboard de cada setor e sua ordem.
- **Requisitos Associados:** `RF11`, `RF12`, `US17`, `US18`.

| Coluna | Tipo PostgreSQL | Tipo Django | Obrig. | Padrão | Constraints / Relacionamentos |
| --- | --- | --- | --- | --- | --- |
| `id_configuracao` | `integer` (`SERIAL`) | `AutoField` | Sim | sequência | `PK` |
| `id_setor` | `integer` | `ForeignKey` | Sim | — | `FK -> setores(id_setor) ON DELETE PROTECT`; `UNIQUE (id_setor, id_indicador)` |
| `id_indicador` | `integer` | `ForeignKey` | Sim | — | `FK -> indicadores(id_indicador) ON DELETE PROTECT` |
| `exibir` | `boolean` | `BooleanField` | Sim | `true` | Índice `(id_setor, exibir, ordem)` |
| `ordem` | `smallint` | `PositiveSmallIntegerField` | Sim | `1` | Ordem visual no painel |
| `id_usuario_atualizacao` | `integer` | `ForeignKey` | Não | `NULL` | `FK -> usuarios(id_usuario) ON DELETE SET NULL` |
| `atualizado_em` | `timestamptz` | `DateTimeField` | Sim | `now()` | — |

---

## 10. Tabela `auditoria_consultas_ia` (`sector.AuditoriaConsultaIA`)
- **Finalidade:** Estrutura persistente de auditoria para futuras interações do Assistente GAFIA na Parte 7.
- **Requisitos Associados:** `RF35`, `RF36`, `RNF11`–`RNF14`, `US28`, `US29`.

| Coluna | Tipo PostgreSQL | Tipo Django | Obrig. | Padrão | Constraints / Relacionamentos |
| --- | --- | --- | --- | --- | --- |
| `id_auditoria` | `bigint` (`BIGSERIAL`) | `BigAutoField` | Sim | sequência | `PK` |
| `id_usuario` | `integer` | `ForeignKey` | Sim | — | `FK -> usuarios(id_usuario) ON DELETE PROTECT`; índice `(id_usuario, criado_em)` |
| `id_setor_contexto` | `integer` | `ForeignKey` | Não | `NULL` | `FK -> setores(id_setor) ON DELETE PROTECT` |
| `pergunta` | `text` | `TextField` | Sim | — | `CHECK (pergunta <> '')` |
| `resposta` | `text` | `TextField` | Sim | `''` | — |
| `periodo_inicio` | `date` | `DateField` | Não | `NULL` | `CHECK (periodo_inicio <= periodo_fim)` |
| `periodo_fim` | `date` | `DateField` | Não | `NULL` | — |
| `views_consultadas` | `jsonb` | `JSONField` | Sim | `'[]'` | Lista de views/indicadores consultados |
| `modelo_roteador` | `varchar(80)` | `CharField` | Sim | `''` | Ex.: `qwen2.5:1.5b` |
| `modelo_resposta` | `varchar(80)` | `CharField` | Sim | `''` | Ex.: `llama3.2:3b` |
| `latencia_ms` | `integer` | `PositiveIntegerField` | Não | `NULL` | Tempo de resposta em ms (`RNF14`) |
| `sucesso` | `boolean` | `BooleanField` | Sim | `true` | — |
| `erro_detalhe` | `varchar(255)` | `CharField` | Sim | `''` | — |
| `criado_em` | `timestamptz` | `DateTimeField` | Sim | `now()` | — |
