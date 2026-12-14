# Investigação assistida por IA

> Estado: investigação realizada em 2026-12-09 contra a stack local Mainstage.
> Os valores abaixo foram obtidos por ferramentas MCP ou pela saída real do k6.

## Perguntas feitas ao agente

1. Liste os datasources disponíveis e identifique Prometheus, Loki e Tempo.
2. Consulte a série recente de RPS, a proporção de 5xx e o p95 do endpoint
   `GET /live-sync/track`.
3. Encontre logs `catalog_lookup_failed` no Loki e extraia `trace_id` e `span_id`.
4. Abra o `trace_id` no Tempo e confirme se os spans HTTP e `catalog.lookup`
   registraram erro.
5. Consulte o dashboard provisionado e o estado da regra
   `mainstage-latency-slo`.

## Ferramentas MCP acionadas

| Ferramenta | Consulta/parâmetros | Resultado observado |
|---|---|---|
| `list_datasources` | `limit=100` | Prometheus, Loki e Tempo encontrados |
| `query_prometheus` | Série histórica, 30 minutos, step 30 s, expressão RPS | Pico de 52,49; 144,94; 52,28 req/s durante a janela |
| `query_prometheus` | Série histórica da taxa de 5xx, 30 minutos | 5,0% a 5,03% durante os três pontos de carga |
| `query_prometheus` | Série histórica do histograma p95, 30 minutos | Aproximadamente 4,77; 4,60; 4,57 ms |
| `query_loki_logs` | `{service_name="mainstage-live-sync"} |= "Music catalog lookup failed"` | Logs HTTP 503 com `trace_id` e `span_id` |
| `get_tempo_trace` | Trace `10931a4131a12dba0462d51ccd612ebe`, span `c93977e5281225b2` | Spans `GET /live-sync/track` e `catalog.lookup` em erro |
| `get_dashboard_by_uid` | UID `mainstage-red` | Dashboard provisionado encontrado, 4 painéis, meta provisionada |
| `alerting_rules_read` | Operação `get`, UID `mainstage-latency-slo` | Regra encontrada no estado `normal`, health `ok` |

## Achados

- Janela do teste: execução k6 final de 50 s em 2026-12-09.
- RPS do k6: 147,98 req/s no agregado da execução.
- Latência p95 do k6: 22,93 ms.
- `injected_503_responses`: 371 respostas (7,4072/s).
- Taxa 5xx no Prometheus: 5,0% a 5,03% na série histórica da janela.
- Latência p95 no histograma da aplicação: três amostras históricas próximas
  de 4,77 ms, 4,60 ms e 4,57 ms.
- `trace_id` do erro: `10931a4131a12dba0462d51ccd612ebe`.
- `span_id` HTTP associado: `c93977e5281225b2`.
- Evidência do trace no Tempo: span HTTP `GET /live-sync/track`, status 503 e
  span filho `catalog.lookup` em erro, com exceção
  `UpstreamUnavailable: music catalog is unavailable`.

## Validação crítica

As consultas PromQL usadas nesta investigação correspondem às expressões dos
painéis do dashboard RED. O k6 confirmou 7.412 requisições, 371 respostas 503
injetadas e p95 de 22,93 ms. O Loki confirmou o mesmo caminho de falha com
HTTP 503 e o Tempo confirmou a exceção no span `catalog.lookup`.

- Acerto: a ligação entre Loki e Tempo foi corroborada pelo mesmo `trace_id` e
  pelo status HTTP 503.
- Acerto: a taxa 5xx não ficou próxima de zero no intervalo da carga; a série
  Prometheus registrou cerca de 5%.
- Limitação dos números MCP: o MCP encontrou séries históricas durante a carga,
  mas consultas instantâneas depois da carga retornaram `0`/`NaN` quando já não
  havia amostras recentes. Por isso, os valores históricos foram preferidos.
- Diferença de p95: o histograma interno da aplicação mede a duração no servidor
  e mostrou cerca de 4,6 ms; o k6 mede a latência ponta a ponta do cliente e
  mostrou 22,93 ms. São métricas válidas, mas não são denominadores equivalentes.
- Validação: o resultado k6 foi obtido da saída do próprio container;
  `http_req_failed` mostrou 0% porque o k6 foi configurado para aceitar 503 como
  resposta esperada. As respostas 503 reais continuam visíveis nas métricas
  Prometheus e nos logs Loki.

## Como reproduzir

1. Inicie a stack pelo README e aguarde o container `k6` terminar.
2. Conecte o agente MCP a `http://localhost:8000/mcp`.
3. Faça as perguntas acima e guarde as chamadas de ferramentas e respostas.
4. Verifique um `trace_id` do log no Tempo e confira os valores no Grafana.
5. Substitua todos os campos “a registrar” por evidência observada.
