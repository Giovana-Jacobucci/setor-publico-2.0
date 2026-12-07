# Manual do Colaborador e Guias Setoriais — SIGDEI

## 1. Fluxo Diário (`atendimentos.html`)
1. Faça login com sua matrícula e conclua o 1º acesso se solicitado.
2. Informe o **CNPJ** (numérico ou alfanumérico, 14 caracteres). Se a empresa já existir, os dados cadastrais e o histórico resumido de fomento serão carregados automaticamente; se for nova, informe Razão Social e Ramo de Atividade.
3. Selecione a data (não futura), o desfecho e preencha os campos específicos carregados dinamicamente para o seu setor.

## 2. Guias Setoriais Vigentes
- **Banco do Povo (`BP01`–`BP12`):** Tipo/etapa (`Consulta/simulação`, `Proposta protocolada`, `Em análise`, `Aprovada`, `Indeferida`, `Liberada`, `Desistência`), valores solicitado/aprovado (`BP03 <= BP02`), prazo, finalidade, datas (`BP06 <= BP07 <= BP08`), motivo de indeferimento, pessoas ocupadas/previsão e orientação prévia SEBRAE (`Sim`/`Não`/`Não sabe`).
- **PAT (`PT01`–`PT11`):** Tipo (`Captação de vaga`, `Encaminhamento`, `Orientação à empresa`), quantidade de vagas, ocupação CBO, faixa salarial, escolaridade, experiência, encaminhados, contratados e datas.
- **SEBRAE Aqui (`SB01`–`SB09`):** Tipo (`Orientação individual`, `Consultoria`, `Formalização de MEI`, `Alteração/baixa`, `Regularização`, `Curso/oficina`, `Palestra`, `Feira/evento`), tema, estágio, formalização concluída, participantes, carga horária, avaliação (`0..10`) e retorno automático (`SB09`).
- **PROCON (Escopo Reduzido):** Núcleo comum + `PC01` (`Reclamação (CIP)`, `Audiência de conciliação`, `Denúncia`, `Fiscalização`) + desfecho. Não possui indicadores próprios e não compõe indicadores cruzados de fomento.

> **Restrições:** Colaboradores não possuem acesso à gestão de usuários, indicadores cruzados (`IC-01`–`IC-04`) ou Assistente GAFIA.
