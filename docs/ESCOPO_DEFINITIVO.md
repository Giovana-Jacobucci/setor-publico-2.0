# Escopo Definitivo do Sistema — SIGDEI (Revisão Consolidada)

## 1. Fonte e Critério de Consolidação
Este documento consolida o escopo oficial e definitivo do **SIGDEI**, aplicando a hierarquia normativa estabelecida na Parte 1 sobre:
1. As decisões definitivas de arquitetura e escopo aprovadas para finalização do projeto;
2. O documento mestre `Template_4_entrega_rev18-11.docx` (revisão de 18/11/2026, com exclusão formal de todos os itens marcados com texto riscado);
3. Os artefatos de gerenciamento em `sistema/docs/` (`TAP v02/v03`, `EAP v02`, `Dicionários da EAP v01/v02`, `Matriz RACI v02`, `Cronograma v01`, `PDM`).

---

## 2. Resumo Quantitativo de Requisitos Vigentes
Conforme validado na revisão de 18/11/2026 do Template:
- **Requisitos Funcionais Vigentes:** **40 RFs** (`RF01` a `RF31` e `RF33` a `RF41`; `RF32` removido em 15/11/2026).
- **Requisitos Não Funcionais Vigentes:** **18 RNFs** (`RNF01` a `RNF15` e `RNF17` a `RNF19`; `RNF16` riscado/removido em 20/09/2026).
- **Regras de Negócio Vigentes:** **26 RNs** (`RN01` a `RN19`, `RN21` a `RN25`, `RN27` e `RN28`; `RN20` e `RN26` riscadas/removidas).
- **User Stories Vigentes:** **26 User Stories** (`US01`–`US06`, `US08`–`US10`, `US12`–`US15`, `US17`–`US29`; `US11` e `US16` riscadas/removidas).

---

## 3. Escopo Funcional Vigente (O Que Está Dentro)

### 3.1 Setores Atendidos
| Código | Setor Oficial | Escopo de Registro | Indicadores Setoriais | Participa de Cruzados (Fomento) |
| --- | --- | --- | --- | --- |
| `BP` | **Banco do Povo** | Núcleo Comum + `BP01` a `BP12` | Sim (`BP-I1` a `BP-I9`) | Sim (`IC-01`, `IC-02`, `IC-03`, `IC-04`) |
| `PAT` | **PAT — Posto de Atendimento ao Trabalhador** | Núcleo Comum + `PT01` a `PT11` | Sim (`PT-I1` a `PT-I9`) | Sim (`IC-02`, `IC-03`, `IC-04`) |
| `SEBRAE` | **SEBRAE Aqui** | Núcleo Comum + `SB01` a `SB09` | Sim (`SB-I1` a `SB-I8`) | Sim (`IC-01`, `IC-03`, `IC-04`) |
| `PROCON` | **PROCON** | **Escopo Reduzido:** Núcleo Comum + Tipo de Registro (`PC01`) + Desfecho | **Não** (`RF37` rev. 18/11) | **Não** (`RN28`) — CNPJ restrito (`RNF17`, `RN22`) |

### 3.2 Perfis de Acesso Oficiais
A antiga regra `RN26` (permissão individual `visao_estrategica`) está **removida**. Os perfis de negócio são estritamente três:

| Funcionalidade / Escopo | Secretário | Gestor | Colaborador |
| --- | --- | --- | --- |
| Login, Primeiro Acesso, Alterar e Recuperar Senha (frase de segurança) | Sim | Sim | Sim |
| Cadastrar, Editar e Excluir/Inativar Usuários (`RF02`, `RF28`, `RN01`) | **Sim (exclusivo)** | Não | Não |
| Consultar e Pesquisar Usuários (`RF05`–`RF08`) | Todos os setores | Apenas próprio setor | Não (apenas próprio perfil) |
| Cadastrar Empresa por CNPJ e Registrar Atendimento (`RF10`, `RF29`, `RF30`) | Sim (se lotado/autorizado) | Sim (próprio setor) | Sim (próprio setor) |
| Ver aviso de outros setores e histórico autorizado da Empresa (`RF31`, `RF41`) | Sim (inclui PROCON) | Sim (PROCON só se for Gestor PROCON) | Sim (PROCON só se for Colab. PROCON) |
| Visualizar Indicadores e Dashboards Setoriais (`RF14`, `RF23`, `RF24`, `RN15`) | Todos os setores | Apenas próprio setor | Apenas próprio setor |
| Selecionar Indicadores Exibidos no Dashboard (`RF11`, `RF12`) | Qualquer setor | Apenas próprio setor | Não |
| Visualizar Dashboard Consolidado e Relatório Cruzado (`RF33`, `RF34`, `RN15`, `RN19`) | **Sim** | **Sim** (agregados autorizados) | **Não (`403`)** |
| Utilizar o Assistente de IA de Indicadores (`RF35`, `RF36`, `RN19`) | **Sim** | **Sim** | **Não (`403`)** |
| Visualizar CNPJ / detalhes de reclamações do PROCON (`RNF17`, `RN22`) | **Sim** | Apenas Gestor do PROCON | Apenas Colab. do PROCON |

*(Nota: Caso exista superusuário técnico do Django para administração de infraestrutura/migrations, ele não se confunde com os três perfis de negócio acima).*

### 3.3 Cadastro Único de Empresa e Núcleo Comum de Atendimento
- **Cadastro Único de Empresa (`RF29` retificado pela Decisão 6.5):**
  - `cnpj`: `VARCHAR(14)` único, normalizado, aceitando formato numérico ou alfanumérico (`[A-Z0-9]{12}[0-9]{2}`) com cálculo oficial dos dois dígitos verificadores (`RNF19`, `RN21`).
  - `razao_social`: `VARCHAR(255)` obrigatório.
  - `ramo_atividade`: Enumeração fechada de 14 vocações econômicas (`C10` vigente):
    1. Comércio de alimentos e bebidas; 2. Comércio de roupas e calçados; 3. Comércio varejista em geral; 4. Beleza e estética; 5. Saúde e bem-estar; 6. Educação e cursos; 7. Transporte e entregas; 8. Oficina e manutenção; 9. Construção civil e reformas; 10. Indústria e produção; 11. Tecnologia e informática; 12. Serviços profissionais e administrativos; 13. Agropecuária; 14. Outros.
- **Núcleo Comum Definitivo de Atendimento (`RF38` retificado pelas Decisões 6.5 e 17):**
  - `C01 — Data do atendimento`: obrigatória, `<= data_atual` (`RN09`).
  - `C02 — Colaborador`: automático a partir do usuário autenticado (`RN23`).
  - `C03 — Setor`: automático a partir do setor do usuário autenticado (`RN23`).
  - `C05 — CNPJ da Empresa`: obrigatório (`RN27`), dispara busca síncrona (`RF30`), aviso de passagem multissetorial (`RF31`) e histórico compartilhado (`RF41`).
  - `C10 — Ramo de atividade`: herdado automaticamente do cadastro da Empresa (`RN25`).
  - `C11 — Desfecho`: obrigatório (`Resolvido`, `Orientado a procurar outro setor`, `Pendente`, `Não elegível`).
  - Limite máximo de campos obrigatórios digitados por registro: `<= 10` (`RNF18`).

### 3.4 Especificação Oficial de Campos Configuráveis por Setor (`RF39`)
- **Banco do Povo (`BP01`–`BP12`):**
  - `BP01` Etapa da operação (`Consulta/simulação`, `Proposta protocolada`, `Em análise`, `Aprovada`, `Indeferida`, `Liberada`, `Desistência`) — Obrigatório.
  - `BP02` Valor solicitado (`R$ > 0`) — Obrigatório a partir de `Proposta protocolada`.
  - `BP03` Valor aprovado (`R$ <= BP02`) — Obrigatório se `Aprovada` ou `Liberada`.
  - `BP04` Finalidade do crédito (`Capital de giro`, `Investimento fixo`, `Misto`) — Obrigatório.
  - `BP05` Prazo contratado (meses, inteiro) — Obrigatório se `Liberada`.
  - `BP06` Data do protocolo — Obrigatório.
  - `BP07` Data da decisão (`>= BP06`) — Obrigatório se `Aprovada` ou `Indeferida`.
  - `BP08` Data da liberação (`>= BP07`) — Obrigatório se `Liberada`.
  - `BP09` Motivo do indeferimento (`Restrição cadastral`, `Documentação incompleta`, `Inviabilidade do plano`, `Garantia insuficiente`, `Desistência do proponente`) — Obrigatório se `Indeferida`.
  - `BP10` Pessoas ocupadas no negócio hoje (`inteiro >= 0`) — Obrigatório.
  - `BP11` Previsão de novas ocupações (`inteiro >= 0`) — Opcional.
  - `BP12` Recebeu orientação prévia do SEBRAE Aqui? (`Sim`, `Não`, `Não sabe`) — Obrigatório.
- **PAT (`PT01`–`PT11`):**
  - `PT01` Tipo de atendimento (`Captação de vaga`, `Encaminhamento a vaga`, `Orientação à empresa`) — Obrigatório.
  - `PT02` Nº de vagas captadas (`inteiro >= 1`) — Obrigatório se `PT01 = Captação de vaga`.
  - `PT03` Ocupação CBO (FK lista CBO simplificada) — Obrigatório se envolve vaga (`Captação` ou `Encaminhamento`).
  - `PT04` Faixa salarial da vaga (`Até 1 SM`, `1–2 SM`, `2–3 SM`, `Acima de 3 SM`) — Obrigatório se `Captação`.
  - `PT05` Escolaridade exigida (`Fundamental`, `Médio`, `Técnico`, `Superior`) — Obrigatório se `Captação`.
  - `PT06` Exige experiência prévia? (`Sim`/`Não`) — Obrigatório se `Captação`.
  - `PT07` Nº de encaminhamentos realizados (`inteiro >= 1`) — Obrigatório se `PT01 = Encaminhamento a vaga`.
  - `PT08` Resultado do encaminhamento (`Contratado`, `Não contratado`, `Não compareceu`, `Aguardando retorno`) — Obrigatório quando houver retorno.
  - `PT09` Motivo da não contratação (`Perfil não aderente`, `Candidato recusou`, `Vaga cancelada`, `Empresa não retornou`) — Obrigatório se `PT08 = Não contratado`.
  - `PT10` Data de abertura da vaga — Obrigatório se `Captação`.
  - `PT11` Data de preenchimento da vaga (`>= PT10`) — Obrigatório se `PT08 = Contratado`.
- **SEBRAE Aqui (`SB01`–`SB09`):**
  - `SB01` Tipo de atendimento (`Orientação individual`, `Consultoria`, `Formalização de MEI`, `Alteração/baixa MEI`, `Regularização (DAS/declaração)`, `Curso/oficina`, `Palestra`, `Feira/evento`) — Obrigatório.
  - `SB02` Tema do atendimento (`Formalização`, `Plano de negócio`, `Finanças/fluxo de caixa`, `Marketing e vendas`, `Acesso a crédito`, `Inovação/digitalização`, `Tributário`, `Gestão de pessoas`) — Obrigatório.
  - `SB03` Estágio do empreendedor (`Potencial empreendedor`, `Informal`, `MEI`, `ME/EPP`) — Obrigatório.
  - `SB04` Formalização concluída? (`Sim`/`Não`) — Obrigatório se `SB01 = Formalização de MEI`.
  - `SB05` Nº de participantes (`inteiro >= 1`) — Obrigatório se `Curso/oficina`, `Palestra` ou `Feira/evento`.
  - `SB06` Carga horária (`inteiro`, minutos) — Obrigatório se `Curso/oficina`.
  - `SB07` Avaliação do participante (`0–10`) — Opcional.
  - `SB09` Nº de atendimentos anteriores ao mesmo CNPJ — Automático/calculado.
- **PROCON (Escopo Reduzido — `PC01`):**
  - `PC01` Tipo de registro (`Reclamação (CIP)`, `Audiência de conciliação`, `Denúncia`, `Fiscalização`) — Obrigatório (além do Núcleo Comum com `Desfecho`).

### 3.5 Catálogo Oficial de Indicadores Calculados (`RF13`, `RF40`)
- **Banco do Povo:** `BP-I1` (Volume liberado, Barras), `BP-I2` (Ticket médio, Barras), `BP-I3` (Conversão proposta→liberação %, Donut), `BP-I4` (Tempo médio análise dias `BP07-BP06`, Linha), `BP-I5` (Tempo médio protocolo→liberação dias `BP08-BP06`, Linha), `BP-I6` (Indeferimento por motivo %, Donut), `BP-I7` (Distribuição por finalidade %, Donut), `BP-I8` (Ocupações declaradas por R$ 100 mil, Barras), `BP-I9` (Crédito por ramo `C10`, Barras).
- **PAT:** `PT-I1` (Vagas captadas, Barras), `PT-I2` (Vagas preenchidas, Barras), `PT-I3` (Taxa de aproveitamento %, Donut), `PT-I4` (Taxa de preenchimento %, Donut), `PT-I5` (Tempo médio preenchimento dias `PT11-PT10`, Linha), `PT-I6` (Ranking CBOs demandadas, Barras), `PT-I7` (Motivos não contratação %, Donut), `PT-I8` (Empresas parceiras ativas, Barras), `PT-I9` (Perfil salarial %, Donut).
- **SEBRAE Aqui:** `SB-I1` (Atendimentos realizados, Barras), `SB-I2` (MEIs formalizados, Barras), `SB-I3` (Conversão orientação→formalização %, Donut), `SB-I4` (Horas/minutos de capacitação `Σ SB06`, Linha), `SB-I5` (Participantes capacitados `Σ SB05`, Barras), `SB-I6` (Demanda por tema %, Donut), `SB-I7` (Nota média de satisfação, Barras), `SB-I8` (Taxa de retorno %, Donut).
- **Indicadores Cruzados Prioritários (`RF33`, `RF34`):**
  - `IC-01`: Trilha SEBRAE → Banco do Povo (`CNPJ com SEBRAE e BP08 > data SEBRAE ÷ CNPJ atendidos no SEBRAE × 100`, %, Donut).
  - `IC-02`: Retorno em emprego do crédito público (`Σ PT02 de CNPJ financiado com PT10 > BP08 ÷ (Σ BP03 ÷ 100.000)`, número, Barras).
  - `IC-03`: Jornada completa 3 etapas (`contagem de CNPJ com SEBRAE → crédito liberado BP → PAT em ordem cronológica`, número, Barras).
  - `IC-04`: Empresas multissetoriais (`CNPJ em >= 2 setores de fomento ÷ CNPJ distintos nos setores de fomento × 100`, %, Donut + trilha detalhada `RF34`).
  *(Nota sobre `IC-05`, `IC-06`, `IC-09`, `IC-10`, `IC-12`: ver `docs/PENDENCIAS_DECISAO.md`).*

---

## 4. Funcionalidades e Artefatos Removidos do Escopo Ativo (O Que Está Fora)

| Item Removido | Origem Anterior | Motivo / Decisão Oficial | Ação na Parte 2+ |
| --- | --- | --- | --- |
| **Módulo de Projetos e Tarefas** | PI-III / `sistema/backend/projects/`, `projetos.html` | Fora do escopo no Template rev. 18/11 (seção 2.6) e Decisão 6.4 | Desativar/remover app, rotas e item de menu |
| **Módulo de Ofícios** | PI-III / `sistema/backend/oficios/`, `oficios.html` | Fora do escopo no Template rev. 18/11 (seção 2.6) e Decisão 6.4 | Desativar/remover app, rotas e item de menu |
| **Lançamento manual de valores (`Atividade`)** | PI-III / `sector.Atividade`, `indicadores.html` | Substituído por cálculo automático sobre `Atendimento` (`RF10`, `RF40`, `RN24`, Decisão 6.4) | Substituir por Views SQL e catálogo calculado |
| **RAG / Chat Documental / LlamaIndex / Embeddings** | `gafia_docs.py`, `ai_docs/rag.py`, `.local_index/`, `web/` | Decisões 6.4 e 6.6 + `RNF11`–`RNF13` rev. 18/11 | Remover dependências LlamaIndex e rotas documentais |
| **Orquestração n8n e VPS** | `deploy/n8n/`, `README_fluxo_n8n.md`, `TAP v03` | `RNF13` e `RNF15` rev. 18/11 + Decisões 6.4 e 6.6 | Manter apenas referência histórica documental; remover `deploy/n8n` ativo |
| **Campos de Endereço (`CEP`, `Bairro`, `Número`) e `IC-07`** | `RF29` antigo, `C09`, `C10` antigo | Riscados na tabela do Núcleo Comum + Decisão 6.5 | Remover de formulários, models e indicadores |
| **Duração genérica do atendimento** | `RF38` antigo | Sem indicador consumidor (seção 2.5 do Template) + Decisão 6.5 | Não incluir no núcleo comum |
| **CPF de Pessoa Física (`RNF16`)** | `RNF16` riscado, texto residual em `UC01` | Removido em 20/09/2026 + Decisão 17 | Apenas CNPJ completo (`RN27`) |
| **Vínculo por similaridade (`RF32`/`RN20`) e raiz CNPJ (`US11`)** | `EAP v02` 1.5.3, `RN20` e `US11` riscadas | Removidos em 21/09 e 15/11/2026 + Decisão 17 | Vínculo exclusivamente por CNPJ exato validado |
| **Permissão individual `visao_estrategica` (`RN26`)** | `users.visao_estrategica`, `HasStrategicView` | `RN26` riscada em 18/11 + Decisão 9 | Substituir por RBAC de perfil (`Secretário` e `Gestor` via `RN15`/`RN19`) |
| **Indicadores setoriais próprios do PROCON (`PC-I1`–`PC-I8`) e `PC03`–`PC10`** | Seção 4 do Template | `RF37` rev. 18/11 + Decisão 8 | Escopo reduzido do PROCON (núcleo comum + `PC01` + desfecho) |
