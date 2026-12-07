-- View base tipada dos atendimentos do SEBRAE Aqui (SB01..SB07, SB09 + núcleo comum)
CREATE OR REPLACE VIEW vw_ind_sebrae_base AS
SELECT
    a.id AS id_atendimento,
    a.id_empresa,
    e.cnpj,
    e.ramo_atividade,
    a.id_colaborador,
    a.data_atendimento,
    a.desfecho,
    MAX(CASE WHEN c.codigo = 'SB01' THEN v.valor_texto END) AS tipo_atendimento,
    MAX(CASE WHEN c.codigo = 'SB02' THEN v.valor_texto END) AS tema,
    MAX(CASE WHEN c.codigo = 'SB03' THEN v.valor_texto END) AS estagio,
    BOOL_OR(CASE WHEN c.codigo = 'SB04' THEN v.valor_booleano END) AS formalizacao_concluida,
    MAX(CASE WHEN c.codigo = 'SB05' THEN v.valor_inteiro END) AS participantes,
    MAX(CASE WHEN c.codigo = 'SB06' THEN v.valor_inteiro END) AS carga_horaria_min,
    MAX(CASE WHEN c.codigo = 'SB07' THEN v.valor_decimal END) AS avaliacao,
    MAX(CASE WHEN c.codigo = 'SB09' THEN v.valor_inteiro END) AS atendimentos_anteriores
FROM atendimentos a
JOIN setores s ON s.id_setor = a.id_setor AND s.codigo = 'SEBRAE'
JOIN empresas e ON e.id = a.id_empresa
LEFT JOIN valores_campos_atendimento v ON v.id_atendimento = a.id
LEFT JOIN campos_setor c ON c.id_campo = v.id_campo
GROUP BY a.id, a.id_empresa, e.cnpj, e.ramo_atividade, a.id_colaborador, a.data_atendimento, a.desfecho;
