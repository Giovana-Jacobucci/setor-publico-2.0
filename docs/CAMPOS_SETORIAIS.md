# Dicionário e Análise dos Campos Setoriais — SIGDEI (Parte 4)

Este documento registra todos os campos operacionais vigentes dos quatro setores (`BP`, `PAT`, `SEBRAE`, `PROCON`), sua origem, armazenamento no PostgreSQL e as análises de conformidade com `RNF18` e pendências documentais.

---

## 1. Núcleo Comum (`atendimentos`)

| Código | Campo | Origem | Armazenamento | Observação |
|---|---|---|---|---|
| `C01` | `data_atendimento` | Digitado pelo usuário | `atendimentos.data_atendimento` (`DATE`) | Proibida data futura (`RN09`) |
| `C02` | `colaborador` | Automático (usuário autenticado) | `atendimentos.id_colaborador` (`FK PROTECT`) | Imutável (`RN23`) |
| `C03` | `setor` | Automático (setor do usuário autenticado) | `atendimentos.id_setor` (`FK PROTECT`) | Imutável (`RN23`) |
| `C05` | `cnpj` (+ `razao_social` se nova) | Digitado / consultado pelo usuário | `empresas.cnpj` (`VARCHAR(14) UNIQUE`) | Numérico ou alfanumérico (`RNF19`) |
| `C10` | `ramo_atividade` | Herdado de `empresas` (selecionado na 1ª vez) | `empresas.ramo_atividade` (`VARCHAR(80)`) | Lista fechada oficial (`RN25`) |
| `C11` | `desfecho` | Digitado/selecionado pelo usuário | `atendimentos.desfecho` (`VARCHAR(60)`) | `Resolvido`, `Orientado a procurar outro setor`, `Pendente`, `Não elegível` |

> **Campos removidos do escopo:** `CEP`, `bairro`, `número do endereço`, `CPF`, `duração genérica do atendimento`.

---

## 2. Campos Específicos Configurados (`campos_setor` + `valores_campos_atendimento`)

### 2.1 Banco do Povo (`BP01`–`BP12`)
- `BP01` (`enumeracao`, obrigatório): Etapa da operação (`Consulta/simulação`, `Proposta protocolada`, `Em análise`, `Aprovada`, `Indeferida`, `Liberada`, `Desistência`).
- `BP02` (`monetario`, obrigatório a partir de `Proposta protocolada`): Valor solicitado (`> 0`).
- `BP03` (`monetario`, obrigatório em `Aprovada` e `Liberada`): Valor aprovado (`> 0` e `<= BP02`).
- `BP04` (`enumeracao`, obrigatório): Finalidade do crédito (`Capital de giro`, `Investimento fixo`, `Misto`).
- `BP05` (`inteiro`, obrigatório em `Liberada`): Prazo contratado em meses (`>= 1`).
- `BP06` (`data`, obrigatório): Data do protocolo (`<= hoje`).
- `BP07` (`data`, obrigatório em `Aprovada` e `Indeferida`): Data da decisão (`>= BP06`, `<= hoje`).
- `BP08` (`data`, obrigatório em `Liberada`): Data da liberação (`>= BP06`, `>= BP07` se presente, `<= hoje`).
- `BP09` (`enumeracao`, obrigatório em `Indeferida`): Motivo do indeferimento (`Restrição cadastral`, `Documentação incompleta`, `Inviabilidade do plano`, `Garantia insuficiente`, `Desistência do proponente`).
- `BP10` (`inteiro`, obrigatório): Pessoas ocupadas no negócio hoje (`>= 0`).
- `BP11` (`inteiro`, opcional): Previsão de novas ocupações (`>= 0`).
- `BP12` (`enumeracao`, obrigatório): Recebeu orientação prévia do SEBRAE Aqui? (`Sim`, `Não`, `Não sabe` — preserva os três estados sem converter `Não sabe` em `Não`).

### 2.2 Posto de Atendimento ao Trabalhador (`PT01`–`PT11`)
- `PT01` (`enumeracao`, obrigatório): Tipo de atendimento (`Captação de vaga`, `Encaminhamento a vaga`, `Orientação à empresa`).
- `PT02` (`inteiro`, obrigatório em `Captação de vaga`): Número de vagas captadas (`>= 1`).
- `PT03` (`referencia_dominio`, obrigatório em `Captação de vaga` e `Encaminhamento a vaga`): Ocupação CBO (`OcupacaoCBO`).
- `PT04` (`enumeracao`, obrigatório em `Captação de vaga`): Faixa salarial (`Até 1 SM`, `1–2 SM`, `2–3 SM`, `Acima de 3 SM`).
- `PT05` (`enumeracao`, obrigatório em `Captação de vaga`): Escolaridade exigida (`Fundamental`, `Médio`, `Técnico`, `Superior`).
- `PT06` (`booleano`, obrigatório em `Captação de vaga`): Exigência de experiência (`Sim`/`Não`).
- `PT07` (`inteiro`, obrigatório em `Encaminhamento a vaga`): Número de encaminhamentos (`>= 1`).
- `PT08` (`enumeracao`, obrigatório em `Encaminhamento a vaga` com `desfecho != Pendente`): Resultado do encaminhamento.
- `PT09` (`enumeracao`, obrigatório quando `PT08 = Não contratado`): Motivo da não contratação.
- `PT10` (`data`, obrigatório em `Captação de vaga`): Data de abertura da vaga (`<= hoje`).
- `PT11` (`data`, obrigatório quando `PT08 = Contratado`): Data de preenchimento da vaga (`>= PT10` se presente, `<= hoje`).

### 2.3 SEBRAE Aqui (`SB01`–`SB07` e `SB09`)
- `SB01` (`enumeracao`, obrigatório): Tipo de atendimento (`Orientação individual`, `Consultoria`, `Formalização de MEI`, `Alteração/baixa MEI`, `Regularização (DAS/declaração)`, `Curso/oficina`, `Palestra`, `Feira/evento`).
- `SB02` (`enumeracao`, obrigatório): Tema do atendimento.
- `SB03` (`enumeracao`, obrigatório): Estágio do empreendedor (`Potencial empreendedor`, `Informal`, `MEI`, `ME/EPP`).
- `SB04` (`booleano`, obrigatório quando `SB01 = Formalização de MEI`): Formalização concluída?
- `SB05` (`inteiro`, obrigatório em `Curso/oficina`, `Palestra`, `Feira/evento`): Nº de participantes (`>= 1`).
- `SB06` (`inteiro`, obrigatório em `Curso/oficina`): Carga horária em minutos (`>= 1`). Mantido conforme configuração oficial da tabela (distinto do campo comum removido `duração`).
- `SB07` (`decimal`, opcional): Avaliação do participante (`0` a `10`).
- `SB09` (`inteiro`, **automático**): Nº de atendimentos anteriores ao mesmo CNPJ em setores de fomento (calculado no backend dentro da transação, excluindo `PROCON` por `RN22`/`RN28` e bloqueado contra envio manual).

### 2.4 PROCON — Escopo Reduzido (`PC01`)
- `PC01` (`enumeracao`, obrigatório): Tipo de registro (`Reclamação (CIP)`, `Audiência de conciliação`, `Denúncia`, `Fiscalização`).

---

## 3. Análise Quantitativa de `RNF18` (Máximo 10 Campos Obrigatórios por Registro)

| Setor / Cenário | Comuns Digitados (Emp. Existente / Nova) | Específicos Obrigatórios | Total Exigido | Conforme `RNF18` (≤ 10)? |
|---|---|---|---|---|
| **PROCON** | 3 / 5 | 1 (`PC01`) | **4 / 6** | Sim |
| **SEBRAE** (`Orientação`..`Curso/oficina`) | 3 / 5 | 3 a 5 | **6 a 10** | Sim |
| **PAT** (`Encaminhamento`) | 3 / 5 | 4 a 5 | **7 a 10** | Sim |
| **PAT** (`Captação de vaga`) | 3 / 5 | 7 | **10 / 12** | No limite (10) em empresa existente; **ultrapassa (12)** se empresa nova |
| **Banco do Povo** (`Consulta/simulação`) | 3 / 5 | 5 | **8 / 10** | Sim |
| **Banco do Povo** (`Aprovada` / `Indeferida`) | 3 / 5 | 8 | **11 / 13** | **Não (ultrapassa `RNF18`)** |
| **Banco do Povo** (`Liberada`) | 3 / 5 | 9 | **12 / 14** | **Não (ultrapassa `RNF18`)** |

---

## 4. Pendências e Ambiguidades Documentais Registradas
1. **Conflito `RNF18` no Banco do Povo e PAT Captação (empresa nova):** Mantidos todos os campos obrigatórios necessários aos indicadores oficiais sem omissão silenciosa; pendência registrada em `docs/PENDENCIAS_DECISAO.md`.
2. **`BP06` na etapa `Consulta/simulação`:** A tabela oficial define `BP06` (Data do protocolo) como obrigatório incondicional, embora consultas/simulações não possuam protocolo formal.
3. **Identidade de operação de crédito (`BP`) e vínculo vaga→encaminhamento (`PAT`):** A modelagem vigente trata cada atendimento como evento individual vinculado ao CNPJ, sem chave explícita de proposta de crédito ou ID de vaga aberta.
4. **Eventos coletivos do SEBRAE (`SB05`):** Obrigatório 1 CNPJ por atendimento (`RN27`), sem duplicar o número total de participantes entre múltiplos CNPJs.
5. **`SB03 = Informal` vs `RN27`:** Todo atendimento exige CNPJ válido (não há cadastro por CPF).
