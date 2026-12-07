-- View base consolidada dos eventos de fomento econômico (exclusivamente BP, PAT e SEBRAE; exclui PROCON por RN28/RN22)
CREATE OR REPLACE VIEW vw_ind_fomento_eventos AS
SELECT
    a.id AS id_atendimento,
    a.id_empresa,
    e.cnpj,
    e.razao_social,
    e.ramo_atividade,
    s.codigo AS setor_codigo,
    s.nome AS setor_nome,
    a.data_atendimento,
    a.desfecho,
    CASE
        WHEN s.codigo = 'SEBRAE' THEN 'SEBRAE_ATENDIMENTO'
        WHEN s.codigo = 'BP' AND MAX(CASE WHEN c.codigo = 'BP01' THEN v.valor_texto END) = 'Liberada' THEN 'BP_CREDITO_LIBERADO'
        WHEN s.codigo = 'BP' THEN 'BP_ATENDIMENTO'
        WHEN s.codigo = 'PAT' AND MAX(CASE WHEN c.codigo = 'PT01' THEN v.valor_texto END) = 'Captação de vaga' THEN 'PAT_CAPTACAO_VAGA'
        ELSE 'PAT_ATENDIMENTO'
    END AS tipo_evento,
    COALESCE(
        MAX(CASE WHEN c.codigo = 'BP08' THEN v.valor_data END),
        MAX(CASE WHEN c.codigo = 'PT10' THEN v.valor_data END),
        a.data_atendimento
    ) AS data_referencia,
    MAX(CASE WHEN c.codigo = 'BP01' THEN v.valor_texto END) AS bp_etapa,
    MAX(CASE WHEN c.codigo = 'BP03' THEN v.valor_decimal END) AS valor_liberado,
    MAX(CASE WHEN c.codigo = 'BP08' THEN v.valor_data END) AS data_liberacao,
    MAX(CASE WHEN c.codigo = 'PT01' THEN v.valor_texto END) AS pat_tipo,
    MAX(CASE WHEN c.codigo = 'PT02' THEN v.valor_inteiro END) AS vagas_captadas,
    MAX(CASE WHEN c.codigo = 'PT10' THEN v.valor_data END) AS data_abertura_vaga,
    MAX(CASE WHEN c.codigo = 'SB01' THEN v.valor_texto END) AS sebrae_tipo,
    COALESCE(
        MAX(CASE WHEN c.codigo = 'BP01' THEN v.valor_texto END),
        MAX(CASE WHEN c.codigo = 'PT01' THEN v.valor_texto END),
        MAX(CASE WHEN c.codigo = 'SB01' THEN v.valor_texto END),
        'Atendimento'
    ) AS tipo_resumo
FROM atendimentos a
JOIN setores s ON s.id_setor = a.id_setor AND s.codigo IN ('BP', 'PAT', 'SEBRAE')
JOIN empresas e ON e.id = a.id_empresa
LEFT JOIN valores_campos_atendimento v ON v.id_atendimento = a.id
LEFT JOIN campos_setor c ON c.id_campo = v.id_campo
GROUP BY a.id, a.id_empresa, e.cnpj, e.razao_social, e.ramo_atividade, s.codigo, s.nome, a.data_atendimento, a.desfecho;
