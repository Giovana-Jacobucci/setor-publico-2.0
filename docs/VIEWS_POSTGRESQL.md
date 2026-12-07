# Views PostgreSQL e Consultas Parametrizadas — SIGDEI (Parte 5)

## 1. Views Versionadas ([`0008_views_indicadores_postgresql.py`](../sistema/backend/sector/migrations/0008_views_indicadores_postgresql.py))

| View | Arquivo SQL | Tabelas de Origem | Finalidade |
|---|---|---|---|
| `vw_ind_bp_base` | [`banco_povo.sql`](../sistema/backend/sector/sql/views/banco_povo.sql) | `atendimentos`, `setores` (`BP`), `empresas`, `valores_campos_atendimento`, `campos_setor` | Pivota e tipa `BP01..BP12` + núcleo comum para `BP-I1..BP-I9`. |
| `vw_ind_pat_base` | [`pat.sql`](../sistema/backend/sector/sql/views/pat.sql) | `atendimentos`, `setores` (`PAT`), `empresas`, `valores_campos_atendimento`, `campos_setor`, `ocupacoes_cbo` | Pivota e tipa `PT01..PT11` + CBO para `PT-I1..PT-I9`. |
| `vw_ind_sebrae_base` | [`sebrae.sql`](../sistema/backend/sector/sql/views/sebrae.sql) | `atendimentos`, `setores` (`SEBRAE`), `empresas`, `valores_campos_atendimento`, `campos_setor` | Pivota e tipa `SB01..SB07`, `SB09` para `SB-I1..SB-I8`. |
| `vw_ind_fomento_eventos` | [`cross_indicators.sql`](../sistema/backend/sector/sql/views/cross_indicators.sql) | `atendimentos`, `setores` (`IN ('BP','PAT','SEBRAE')`), `empresas`, `valores_campos_atendimento`, `campos_setor` | Consolida eventos de fomento excluindo `PROCON` na origem (`RN28`) para `IC-01..IC-04` e trilhas `RF34`. |

---

## 2. Segurança das Consultas (`PostgresIndicatorQueryPort` + `IndicatorFacade`)
- **Zero SQL dinâmico concatenado:** todas as consultas usam *placeholders* DB-API (`%s`) executados via `connection.cursor().execute(sql, params)`.
- **Registro fechado:** `INDICATOR_STRATEGY_REGISTRY` mapeia estritamente os 30 códigos oficiais; não aceita nomes de views ou classes via requisição HTTP.
- **Autorização aplicada no backend:** `IndicatorFacade` valida perfil (`Secretário`, `Gestor`, `Colaborador`) e escopo setorial antes de executar qualquer consulta SQL.
