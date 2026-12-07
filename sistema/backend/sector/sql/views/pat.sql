-- View base tipada dos atendimentos do PAT (PT01..PT11 + CBO + núcleo comum)
CREATE OR REPLACE VIEW vw_ind_pat_base AS
SELECT
    a.id AS id_atendimento,
    a.id_empresa,
    e.cnpj,
    e.ramo_atividade,
    a.id_colaborador,
    a.data_atendimento,
    a.desfecho,
    MAX(CASE WHEN c.codigo = 'PT01' THEN v.valor_texto END) AS tipo_atendimento,
    MAX(CASE WHEN c.codigo = 'PT02' THEN v.valor_inteiro END) AS vagas_captadas,
    MAX(CASE WHEN c.codigo = 'PT03' THEN v.id_ocupacao_cbo END) AS id_ocupacao_cbo,
    MAX(CASE WHEN c.codigo = 'PT03' THEN cbo.codigo END) AS cbo_codigo,
    MAX(CASE WHEN c.codigo = 'PT03' THEN cbo.titulo END) AS cbo_titulo,
    MAX(CASE WHEN c.codigo = 'PT04' THEN v.valor_texto END) AS faixa_salarial,
    MAX(CASE WHEN c.codigo = 'PT05' THEN v.valor_texto END) AS escolaridade,
    BOOL_OR(CASE WHEN c.codigo = 'PT06' THEN v.valor_booleano END) AS exige_experiencia,
    MAX(CASE WHEN c.codigo = 'PT07' THEN v.valor_inteiro END) AS encaminhamentos,
    MAX(CASE WHEN c.codigo = 'PT08' THEN v.valor_texto END) AS resultado_encaminhamento,
    MAX(CASE WHEN c.codigo = 'PT09' THEN v.valor_texto END) AS motivo_nao_contratacao,
    MAX(CASE WHEN c.codigo = 'PT10' THEN v.valor_data END) AS data_abertura,
    MAX(CASE WHEN c.codigo = 'PT11' THEN v.valor_data END) AS data_preenchimento
FROM atendimentos a
JOIN setores s ON s.id_setor = a.id_setor AND s.codigo = 'PAT'
JOIN empresas e ON e.id = a.id_empresa
LEFT JOIN valores_campos_atendimento v ON v.id_atendimento = a.id
LEFT JOIN campos_setor c ON c.id_campo = v.id_campo
LEFT JOIN ocupacoes_cbo cbo ON cbo.id_ocupacao = v.id_ocupacao_cbo
GROUP BY a.id, a.id_empresa, e.cnpj, e.ramo_atividade, a.id_colaborador, a.data_atendimento, a.desfecho;
