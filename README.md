# SIGDEI — Sistema de Gestão do Departamento de Desenvolvimento Econômico

Sistema oficial de gestão de atendimentos, empresas e indicadores do **Departamento de Desenvolvimento Econômico de Iracemápolis/SP** (Banco do Povo, PAT, SEBRAE Aqui e PROCON), desenvolvido pela equipe **GAFIA (FHO)**.

## Tecnologias
- **Backend:** Python 3.12+ (testado em 3.14.10), Django 5.2, Django REST Framework, SimpleJWT, `bcrypt`, ReportLab
- **Banco de Dados:** PostgreSQL 16 (26 tabelas, 4 views analíticas, 107 constraints)
- **Frontend:** HTML5, CSS3, JavaScript Vanilla + Chart.js local (sem CDN obrigatória)
- **IA Local (Assistente GAFIA):** Ollama (`qwen2.5:1.5b` + `llama3.2:3b`)

## Instalação Rápida (Windows)
```powershell
powershell -ExecutionPolicy Bypass -File scripts\install_windows.ps1
.\.venv\Scripts\python.exe sistema\backend\manage.py bootstrap_secretario
powershell -ExecutionPolicy Bypass -File scripts\start_windows.ps1
```
Acesse `/health/ready/` ou abra `sistema/frontend/index.html`.

## Testes Automatizados
```powershell
.\.venv\Scripts\python.exe sistema\backend\manage.py test users sector reports ai_docs --noinput
```

## Documentação e Manuais
- [Manual de Instalação Windows](docs/MANUAL_INSTALACAO_WINDOWS.md) | [Manual Linux](docs/MANUAL_INSTALACAO_LINUX.md)
- Manuais de uso: [Secretário](docs/manuais/MANUAL_SECRETARIO.md) | [Gestor](docs/manuais/MANUAL_GESTOR.md) | [Colaborador](docs/manuais/MANUAL_COLABORADOR.md) | [Assistente GAFIA](docs/manuais/MANUAL_ASSISTENTE_GAFIA.md) | [Administração Técnica](docs/manuais/MANUAL_ADMINISTRACAO_TECNICA.md)
- Qualidade e Entrega: [Relatório de Qualidade](docs/RELATORIO_QUALIDADE_SOFTWARE.md) | [Relatório de Implantação](docs/RELATORIO_IMPLANTACAO.md) | [Termo de Entrega](docs/TERMO_ENTREGA.md)
