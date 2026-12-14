# Mainstage Live Sync — Observability Challenge

API Flask para sincronizar metadados de faixas, instrumentada com OpenTelemetry.
A integração musical é um catálogo local simulado; isso mantém a execução
reprodutível e permite exercitar uma falha controlada sem depender de terceiros.

## Requisitos

- Docker com Docker Compose v2.
- Para testes fora dos containers: Python 3.12+ e `pip`.

## Subir tudo

No PowerShell:

```powershell
Copy-Item .env.example .env
# Edite .env e defina senhas/tokens locais fortes antes de iniciar.
docker compose up --build
```

Esse comando inicia o serviço Flask, `grafana/otel-lgtm`, o bootstrap de token
Viewer do Grafana, `grafana/mcp-grafana` e executa o cenário k6 (o container k6
termina depois do teste; os outros serviços continuam ativos). A stack envia
traces, logs JSON e métricas OTLP pela rede interna do Compose.

| Serviço | Endereço |
|---|---|
| API | <http://localhost:8080> |
| Grafana | <http://localhost:3000> |
| MCP streamable HTTP | <http://localhost:8000/mcp> |
| OTLP HTTP (local) | <http://localhost:4318> |

O usuário e a senha do Grafana são configurados por `GRAFANA_ADMIN_USER` e
`GRAFANA_ADMIN_PASSWORD` no `.env`. O MCP fica mapeado somente para `127.0.0.1` e exige o bearer token
`MCP_GRAFANA_SERVER_TOKEN`. Seu service account tem role `Viewer` e o servidor
desabilita ferramentas de escrita. A credencial Grafana é criada pelo serviço
de bootstrap, fica em volume Docker e é legível apenas pelo usuário do container
MCP; ela não é armazenada no repositório. O envio opcional de estatísticas de
uso do MCP está desativado.

O dashboard **Mainstage Live Sync · Operations** e os alertas são provisionados
automaticamente. O painel reúne throughput, volume de requisições, erros 4xx/5xx,
latências p50/p95/p99, distribuição de latência, Apdex e logs estruturados. O
Apdex usa T = 300 ms (satisfeito até 300 ms, tolerável até 1.200 ms); o SLO é:
pelo menos 99% das requisições do endpoint concluídas em até 300 ms, calculado
numa janela móvel de cinco minutos.

O dashboard **Mainstage · Infrastructure** acompanha o scrape e o processo do
OpenTelemetry Collector (uptime, CPU e memória RSS), a ocupação das filas OTLP,
os sinais recebidos/exportados, falhas/recusas de ingestão e o tráfego HTTP da
API. CPU e memória representam o processo do Collector, não os containers
individuais. A stack ainda não coleta CPU, memória, disco ou rede por container
ou host, nem disponibilidade individual de Grafana, Loki e Tempo no Prometheus.

O dashboard também contém o mapa completo da arquitetura em
[mainstage-architecture.dot](./grafana/dashboards/mainstage-architecture.dot),
além do Node Graph nativo do Grafana alimentado pelas métricas de service graph
do Tempo. O Node Graph mostra dependências observadas nos traces; o catálogo é
simulado dentro do processo da API, portanto não aparece como um serviço
separado.

Alertas provisionados:

- **HTTP 5xx elevado**: taxa acima de 5% por cinco minutos.
- **SLO de latência**: menos de 99% das requisições abaixo de 300 ms por um minuto.
- **p95 elevado**: latência p95 acima de 500 ms por cinco minutos.
- **Queda de throughput**: volume nos últimos cinco minutos abaixo de metade da
  média dos cinco-minutos da hora anterior, desde que a referência tenha mais de
  20 requisições; dispara após dez minutos.

O alerta de throughput compara a aplicação com seu tráfego recente e não equivale
a um alerta de processo indisponível. A stack não exporta uma métrica de probe
externo/estado do processo para o Grafana; períodos sem amostras aparecem como
ausência de dados, não como confirmação de indisponibilidade.
Consulte [docs/alertas.md](./docs/alertas.md) para thresholds, expressões
PromQL, severidades e procedimentos de investigação de cada regra.

## API

```powershell
curl.exe "http://localhost:8080/live-sync/track?artist=Foo%20Fighters&title=Everlong"
curl.exe "http://localhost:8080/live-sync/track?artist=Foo%20Fighters&title=Everlong&simulate_error=true"
```

A primeira chamada retorna os metadados esperados. `simulate_error=true` simula
falha do catálogo e retorna HTTP 503 sem encerrar o processo. Também é possível
configurar `UPSTREAM_FAILURE_RATE` (por exemplo `0.01`) para injetar falhas
aleatórias em chamadas normais. `/health` é o health check do container.

## Ligar um agente ao MCP

O servidor MCP usa transporte streamable HTTP em `http://localhost:8000/mcp`.
Por exemplo, configure um cliente compatível com MCP com:

```json
{
  "mcpServers": {
    "grafana": {
      "url": "http://localhost:8000/mcp",
      "headers": {
        "Authorization": "Bearer <valor-local-de-MCP_GRAFANA_SERVER_TOKEN>"
      }
    }
  }
}
```

A forma exata da configuração depende do cliente. O agente deve conseguir
consultar Prometheus, Loki e Tempo. O MCP não recebe o token do Grafana no cliente:
ele usa internamente o token Viewer provisionado pelo Compose.

Prompt sugerido para investigação (rode k6 primeiro):

> Investigue a janela recente do serviço `mainstage-live-sync`. Consulte as
> métricas no Prometheus para calcular RPS, taxa de 5xx e latência p95; encontre
> um log `catalog_lookup_failed` no Loki e use o `trace_id` para localizar o trace
> correspondente no Tempo. Informe intervalo consultado, ferramentas MCP
> acionadas, valores e limitações. Não infira valores ausentes.

Registre as chamadas reais e a validação humana em [INVESTIGACAO-IA.md](./INVESTIGACAO-IA.md).

## Testes locais

```powershell
python -m pip install -r requirements.txt
python -m pip install pytest
python -m pytest -q
python -m json.tool grafana/dashboards/mainstage-red.json
```

Para executar novamente só o teste de carga:

```powershell
docker compose run --rm k6
```

## Limites e segurança

- Não coloque tokens reais em arquivos versionados. `.env` está no `.gitignore`.
- O token de service account é de role Viewer; MCP write tools estão desativadas.
- A porta MCP está exposta somente em loopback, apropriada para desenvolvimento
  local, não para publicar diretamente numa rede.
- O parâmetro `simulate_error` é apenas um injetor de falha de demonstração.
- A investigação assistida por IA está registrada em
  [INVESTIGACAO-IA.md](./INVESTIGACAO-IA.md). Os campos pessoais de
  [EXPERIENCIA.md](./EXPERIENCIA.md) devem ser preenchidos pelo candidato.
