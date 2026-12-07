# Pendências para Implantação Definitiva na Prefeitura — SIGDEI

| Item | Situação | Impacto |
|---|---|---|
| Equipamento e SO definitivo (Windows Server ou Linux) | Pendente de definição institucional | Condiciona escolha final entre `Waitress` e `Gunicorn`/`systemd` |
| Endereço IP interno, hostname/DNS e certificado HTTPS | Pendente de infraestrutura municipal | Condiciona ativação de `DJANGO_SECURE_SSL_REDIRECT=1` e proxy TLS |
| Política institucional de backup, retenção, RPO e RTO | Proposta técnica pronta; aguarda aprovação | Define agendamento no servidor definitivo |
| Limite oficial de tempo de resposta do Assistente (`RNF14`) | Pendente de acordo da equipe (`PEND-03`) | Mediana atual em CPU i5-1135G7: `28,85 s` |
| Responsável técnico municipal e credenciais iniciais | Pendente de designação | Execução de `bootstrap_secretario` no ambiente final |
| Automação visual E2E em navegador | Bloqueado neste ambiente (sem MCP `chrome_devtools`) | Recomendado validar visualmente em navegador antes do go-live |
