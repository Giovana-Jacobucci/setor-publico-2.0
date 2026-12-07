# Ferramentas Autorizadas do Assistente GAFIA (`ToolRegistry`)

Implementado em `sistema/backend/ai_docs/tools/registry.py`. Os modelos LLM **não** possuem acesso direto ao PostgreSQL nem executam SQL livre; toda leitura oficial passa por esta lista fechada de **8 ferramentas** sobre `IndicatorFacade`:

| Ferramenta | Parâmetros Obrigatórios | Parâmetros Opcionais | Finalidade |
|---|---|---|---|
| `consultar_indicador` | `codigo_indicador`, `data_inicio`, `data_fim` | `setor`, `periodo_relativo` | Consulta um indicador oficial específico autorizado ao usuário. |
| `consultar_indicadores_setoriais` | `data_inicio`, `data_fim` | `setor`, `codigos_indicadores`, `periodo_relativo` | Lista até 9 indicadores do setor autorizado no período. |
| `consultar_indicadores_cruzados` | `data_inicio`, `data_fim` | `indicadores`, `periodo_relativo` | Consulta `IC-01` a `IC-04` (exclui PROCON). |
| `comparar_periodos` | `codigo_indicador`, `inicio_a`, `fim_a`, `inicio_b`, `fim_b` | `setor` | Compara valor e diferença absoluta entre dois períodos. |
| `consultar_evolucao` | `codigo_indicador`, `data_inicio`, `data_fim` | `granularidade` | Série temporal mensal ou anual oficial. |
| `consultar_definicao_indicador` | `codigo_indicador` | — | Fórmula, unidade, tipo de gráfico e view de origem no catálogo. |
| `consultar_resumo_autorizado` | `data_inicio`, `data_fim` | `setor`, `abrangencia` | Resumo gerencial conforme escopo do usuário (Secretário ou Gestor). |
| `projetar_tendencia_indicador` | `codigo_indicador`, `data_inicio`, `data_fim` | `horizonte_meses` (1–6) | Regressão linear simples sobre série mensal oficial para projeção estatística. |

Todas as entradas passam por validação estrita de schema (parâmetros desconhecidos ou ausentes geram `ValidationError`) e verificação de autorização por perfil/setor em `IndicatorFacade`.
