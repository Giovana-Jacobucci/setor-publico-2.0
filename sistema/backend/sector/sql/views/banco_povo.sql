-- View base tipada dos atendimentos do Banco do Povo (BP01..BP12 + núcleo comum)
CREATE OR REPLACE VIEW vw_ind_bp_base AS
SELECT
    a.id AS id_atendimento,
    a.id_empresa,
    e.cnpj,
    e.ramo_atividade,
    a.id_colaborador,
    a.data_atendimento,
    a.desfecho,
    MAX(CASE WHEN c.codigo = 'BP01' THEN v.valor_texto END) AS etapa,
    MAX(CASE WHEN c.codigo = 'BP02' THEN v.valor_decimal END) AS valor_solicitado,
    MAX(CASE WHEN c.codigo = 'BP03' THEN v.valor_decimal END) AS valor_aprovado,
    MAX(CASE WHEN c.codigo = 'BP04' THEN v.valor_texto END) AS finalidade,
    MAX(CASE WHEN c.codigo = 'BP05' THEN v.valor_inteiro END) AS prazo_meses,
    MAX(CASE WHEN c.codigo = 'BP06' THEN v.valor_data END) AS data_protocolo,
    MAX(CASE WHEN c.codigo = 'BP07' THEN v.valor_data END) AS data_decisao,
    MAX(CASE WHEN c.codigo = 'BP08' THEN v.valor_data END) AS data_liberacao,
    MAX(CASE WHEN c.codigo = 'BP09' THEN v.valor_texto END) AS motivo_indeferimento,
    MAX(CASE WHEN c.codigo = 'BP10' THEN v.valor_inteiro END) AS pessoas_ocupadas,
    MAX(CASE WHEN c.codigo = 'BP11' THEN v.valor_inteiro END) AS previsao_ocupacoes,
    MAX(CASE WHEN c.codigo = 'BP12' THEN v.valor_texto END) AS orientacao_sebrae
FROM atendimentos a
JOIN setores s ON s.id_setor = a.id_setor AND s.codigo = 'BP'
JOIN empresas e ON e.id = a.id_empresa
LEFT JOIN valores_campos_atendimento v ON v.id_atendimento = a.id
LEFT JOIN campos_setor c ON c.id_campo = v.id_campo
GROUP BY a.id, a.id_empresa, e.cnpj, e.ramo_atividade, a.id_colaborador, a.data_atendimento, a.desfecho;
