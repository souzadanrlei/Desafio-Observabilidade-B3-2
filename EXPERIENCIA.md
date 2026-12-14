# Experiência com observabilidade e IA

> **Preencher pelo candidato antes da entrega.** Experiência profissional e uso
> pessoal são informações individuais; este arquivo não presume nem inventa
> ferramentas, empresas, tamanhos de ambiente ou tempo de uso.

## Experiência com observabilidade

- Ferramenta(s):
- Contexto / tamanho do ambiente:
- Papel e responsabilidades:
- Tempo de uso:

## Tradução da solução para a ferramenta que mais domino

Em até meia página, descreva como implementaria nessa ferramenta:

- Painel RED (RPS, erros e p95) e as consultas usadas;
- Correlação de logs com traces por trace ID;
- SLO de 99% das requisições abaixo de 300 ms e seu alerta.

## Agentes de IA e MCP

- Experiência em trabalho ou projetos pessoais: **a preencher pelo candidato**.
- Agente/modelo e MCPs utilizados: nesta entrega foi utilizado um assistente
  integrado ao Copilot SDK no VS Code conectado ao Grafana MCP via transporte
  streamable HTTP. Foram acionadas ferramentas de datasources, Prometheus, Loki,
  Tempo, dashboard e alertas. O modelo não ficou visível no contexto disponível.
- Exemplo de benefício, limitação ou cuidado observado: **a preencher pelo
  candidato**. Como evidência técnica deste projeto, o MCP encontrou os logs
  de erro e o mesmo `trace_id` no Tempo; números instantâneos fora da janela de
  carga foram descartados em favor das séries históricas verificadas.
