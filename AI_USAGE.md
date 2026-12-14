# Registro de uso de IA

## Ferramenta e modelo

- Ferramenta: assistente de IA integrado ao Copilot SDK no VS Code.
- Modelo: não ficou visível no contexto desta sessão; confirmar no histórico da
  ferramenta antes da entrega se o cliente mostrar essa informação.
- Uso: estrutura Flask e telemetria, testes, Compose, provisionamento Grafana/MCP,
  dashboard, alerta e documentação foram preparados com assistência da IA.

## Prompt que funcionou

O enunciado completo do desafio, com a escolha explícita do cenário
**Mainstage Live Sync**, serviu como prompt de requisitos. A decisão de cenário
foi confirmada antes de iniciar as alterações, evitando misturar requisitos dos
dois cenários.

## Prompt que não foi suficiente e ajuste no harness

O primeiro contexto continha o enunciado com os dois cenários, sem indicar qual
implementar. Isso não permitia cumprir a regra “escolha apenas 1”. A mudança no
harness foi exigir a confirmação do cenário antes de editar. O `AGENTS.md`
também proíbe inventar resultados de carga, chamadas MCP e experiências pessoais.

## Validação humana necessária

Os testes, o Compose e o JSON do dashboard foram validados localmente. Uma
execução k6 final foi realizada e os resultados foram conferidos na saída real
do container. A investigação em
[INVESTIGACAO-IA.md](./INVESTIGACAO-IA.md) registra as ferramentas MCP
efetivamente acionadas e os resultados brutos relevantes. Os campos pessoais
de [EXPERIENCIA.md](./EXPERIENCIA.md) ainda devem ser preenchidos pelo candidato.
