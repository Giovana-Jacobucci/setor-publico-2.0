# Dicionário Oficial de Indicadores — SIGDEI (Parte 5)

Este documento descreve os **30 indicadores oficiais** do SIGDEI (`BP-I1`–`BP-I9`, `PT-I1`–`PT-I9`, `SB-I1`–`SB-I8`, `IC-01`–`IC-04`), suas fórmulas determinísticas, fontes SQL no PostgreSQL, tratamento de divisão por zero/ausência de dados e limitações/pendências.

> **Escopo:**
> - **Implementados (29):** `BP-I1`, `BP-I2`, `BP-I4`..`BP-I9`, `PT-I1`..`PT-I4`, `PT-I6`..`PT-I9`, `SB-I1`..`SB-I8`, `IC-01`..`IC-04`.
> - **Provisório (1):** `BP-I3` (sem identificador único de operação de crédito ligando proposta e liberação — `PEND-07`).
> - **Dependente de vínculo (`NAO_CALCULAVEL` sem dados simultâneos):** `PT-I5` (aguarda vínculo direto captação→contratação — `PEND-07`).
> - **Removidos do escopo:** `PC-I1`–`PC-I8` (PROCON em escopo reduzido) e `IC-05`–`IC-12`.

---

## 1. Banco do Povo (`BP-I1` a `BP-I9`) — View `vw_ind_bp_base`

| Código | Nome | Tipo / Gráfico | Unidade | Data Ref. | Fórmula Oficial | Status / Observações |
|---|---|---|---|---|---|---|
| `BP-I1` | Volume de crédito liberado | `numero` / `bar` | `R$` | `BP08` (`data_liberacao`) | `SUM(BP03)` onde `BP01 = 'Liberada'` | Implementado (`OK` / `SEM_DADOS`) |
| `BP-I2` | Ticket médio | `numero` / `bar` | `R$` | `BP08` | `BP-I1 ÷ COUNT(Liberada)` | Trata `COUNT=0` (`NAO_CALCULAVEL`) |
| `BP-I3` | Taxa de conversão proposta → liberação | `porcentagem` / `doughnut` | `%` | `BP08` / `BP06` | `COUNT(Liberada) ÷ COUNT(Proposta+) × 100` | **`PROVISORIO`** (`PEND-07`) |
| `BP-I4` | Tempo médio de análise | `tempo_dias` / `line` | `dias` | `BP07` | `AVG(BP07 - BP06)` | Exclui datas nulas |
| `BP-I5` | Tempo médio protocolo → liberação | `tempo_dias` / `line` | `dias` | `BP08` | `AVG(BP08 - BP06)` em `Liberada` | Exclui datas nulas |
| `BP-I6` | Taxa de indeferimento por motivo | `porcentagem` / `doughnut` | `%` | `BP07` | `COUNT(BP09) ÷ COUNT(Indeferida) × 100` | Agrupado pelos motivos oficiais |
| `BP-I7` | Distribuição por finalidade | `porcentagem` / `doughnut` | `%` | `C01` | `COUNT(BP04) ÷ COUNT(BP) × 100` | População: todos os registros BP do período |
| `BP-I8` | Ocupações declaradas por R$ 100 mil | `numero` / `bar` | `ocupações / R$ 100 mil` | `BP08` | `SUM(BP10) ÷ (BP-I1 ÷ 100.000)` | Declaração em `Liberada`; não implica causalidade |
| `BP-I9` | Crédito liberado por ramo | `numero` / `bar` | `R$` | `BP08` | `SUM(BP03)` agrupado por `C10` (`ramo_atividade`) | Apenas `Liberada` |

---

## 2. PAT (`PT-I1` a `PT-I9`) — View `vw_ind_pat_base`

| Código | Nome | Tipo / Gráfico | Unidade | Data Ref. | Fórmula Oficial | Status / Observações |
|---|---|---|---|---|---|---|
| `PT-I1` | Vagas captadas no período | `numero` / `bar` | `vagas` | `PT10` | `SUM(PT02)` em `Captação de vaga` | Implementado |
| `PT-I2` | Vagas preenchidas | `numero` / `bar` | `contratações` | `C01` | `COUNT(*)` onde `PT08 = 'Contratado'` | Contagem de registros contratados |
| `PT-I3` | Taxa de aproveitamento | `porcentagem` / `doughnut` | `%` | `C01` | `PT-I2 ÷ SUM(PT07) × 100` | Trata `SUM(PT07)=0` (`NAO_CALCULAVEL`) |
| `PT-I4` | Taxa de preenchimento das vagas | `porcentagem` / `doughnut` | `%` | `C01` / `PT10` | `PT-I2 ÷ PT-I1 × 100` | Não limita artificialmente > 100% |
| `PT-I5` | Tempo médio para preencher vaga | `tempo_dias` / `line` | `dias` | `PT11` | `AVG(PT11 - PT10)` | `NAO_CALCULAVEL` sem `PT10`+`PT11` no registro (`PEND-07`) |
| `PT-I6` | Ranking de ocupações demandadas | `numero` / `bar` | `vagas` | `PT10` | `SUM(PT02)` agrupado por `PT03` (CBO) | Conforme `catalog_definitions.py` |
| `PT-I7` | Motivos de não contratação | `porcentagem` / `doughnut` | `%` | `C01` | `COUNT(PT09) ÷ COUNT(Não contratado) × 100` | Exclui `PT09 IS NULL` |
| `PT-I8` | Empresas parceiras ativas | `numero` / `bar` | `empresas` | `PT10` | `COUNT(DISTINCT id_empresa)` em captações | Exclui orientações |
| `PT-I9` | Perfil salarial das vagas ofertadas | `porcentagem` / `doughnut` | `%` | `PT10` | `COUNT(PT04) ÷ COUNT(Captações) × 100` | Contagem por registro de captação |

---

## 3. SEBRAE Aqui (`SB-I1` a `SB-I8`) — View `vw_ind_sebrae_base`

| Código | Nome | Tipo / Gráfico | Unidade | Data Ref. | Fórmula Oficial | Status / Observações |
|---|---|---|---|---|---|---|
| `SB-I1` | Atendimentos realizados | `numero` / `bar` | `atendimentos` | `C01` | `COUNT(*)` | Implementado |
| `SB-I2` | MEIs formalizados no período | `numero` / `bar` | `MEIs` | `C01` | `COUNT(*)` onde `SB04 = TRUE` | Apenas formalizações concluídas |
| `SB-I3` | Conversão orientação → formalização | `porcentagem` / `doughnut` | `%` | `C01` | `SB-I2 ÷ COUNT(SB02 = 'Formalização') × 100` | Trata denominador zero |
| `SB-I4` | Horas de capacitação ofertadas | `tempo_minutos` / `line` | `min` (aux. `horas`) | `C01` | `SUM(SB06)` em `Curso/oficina` | `SB06` mantido na Parte 4; `auxiliar.horas = min/60` |
| `SB-I5` | Participantes capacitados | `numero` / `bar` | `participantes` | `C01` | `SUM(SB05)` em `Curso/oficina`, `Palestra`, `Feira/evento` | 1 CNPJ por registro (`RN27`) |
| `SB-I6` | Demanda por tema | `porcentagem` / `doughnut` | `%` | `C01` | `COUNT(SB02) ÷ COUNT(*) × 100` | Temas oficiais |
| `SB-I7` | Nota média de satisfação | `numero` / `bar` | `nota (0-10)` | `C01` | `AVG(SB07)` onde `SB07 IS NOT NULL` | `0.00` conta como válido; `NULL` ignorado |
| `SB-I8` | Taxa de retorno do empreendedor | `porcentagem` / `doughnut` | `%` | `C01` | `COUNT(DISTINCT id_empresa WHERE SB09 >= 1) ÷ COUNT(DISTINCT id_empresa) × 100` | `SB09` automático (exclui `PROCON`) |

---

## 4. Indicadores Cruzados (`IC-01` a `IC-04`) — View `vw_ind_fomento_eventos`

> **Regra `RN28`:** O `PROCON` é excluído na origem da view `vw_ind_fomento_eventos`.

| Código | Nome | Tipo / Gráfico | Unidade | Condição Temporal | Prevenção de Duplicidade |
|---|---|---|---|---|---|
| `IC-01` | Trilha SEBRAE → Banco do Povo | `porcentagem` / `doughnut` | `%` | `BP08 > C01_SEBRAE` (estrito) | `COUNT(DISTINCT id_empresa)` + `EXISTS` |
| `IC-02` | Retorno em emprego do crédito público | `numero` / `bar` | `vagas / R$ 100 mil` | `PT10 > BP08` (estrito) | `EXISTS` evita multiplicação por múltiplos créditos |
| `IC-03` | Jornada completa (3 etapas) | `numero` / `bar` | `empresas` | `C01_SEBRAE < BP08 < C01_PAT` | `COUNT(DISTINCT id_empresa)` + `EXISTS` encadeado |
| `IC-04` | Empresas multissetoriais | `porcentagem` / `doughnut` | `%` | `COUNT(DISTINCT setor_codigo) >= 2` no período | `CTE` agrupada por `id_empresa` |
