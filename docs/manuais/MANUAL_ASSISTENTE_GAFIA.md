# Manual do Assistente GAFIA — SIGDEI

## 1. Quem Pode Utilizar
Exclusivo para perfis **Secretário** e **Gestor** (`assistente.html`).

## 2. Como Perguntar
- **Indicadores oficiais:** *"Quanto foi liberado em crédito pelo Banco do Povo em 2026?"*, *"Qual o percentual de empresas multissetoriais (IC-04)?"*
- **Comparações e evolução:** *"Compare BP-I1 entre janeiro e fevereiro de 2026."*, *"Mostre a evolução mensal de PT-I1."*
- **Previsões estatísticas:** *"Qual a previsão de tendência do BP-I1 para os próximos 3 meses?"* (regressão linear simples sobre série histórica oficial; estimativa estatística, não garantia).
- **Perguntas gerais/estratégicas:** Dúvidas conceituais e boas práticas de desenvolvimento econômico.

## 3. Boas Práticas e Limites
- Verifique sempre o bloco **Fontes Oficiais** (indicador, período e view PostgreSQL).
- O assistente **não** altera dados no sistema, **não** acessa a internet e **não** expõe dados ou CNPJs do PROCON.
- Em caso de indisponibilidade do Ollama, o sistema exibe resposta determinística com os dados oficiais ou aviso claro sem interromper os demais módulos.
