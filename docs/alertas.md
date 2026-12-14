# Alertas — Mainstage Live Sync

## Objetivo e escopo

Este documento descreve as regras de alerta provisionadas no Grafana para a API
Mainstage Live Sync e orienta a investigação inicial. As definições são mantidas
em [`grafana/provisioning/alerting/alert-rules.yaml`](../grafana/provisioning/alerting/alert-rules.yaml).

As regras consultam o Prometheus e observam a rota `GET /live-sync/track`.
O grupo `mainstage-application` é avaliado a cada **1 minuto**. Os limites de
duração usam o histograma da aplicação, atualmente em **milissegundos**.

## Resumo das regras

| Alerta | Condição | Janela e persistência | Severidade |
|---|---|---|---|
| Mainstage elevated HTTP 5xx rate | Mais de 5% de respostas 5xx | Razão móvel de 5 min; condição por 5 min | `critical` |
| Mainstage latency SLO below 99% | Menos de 99% das respostas em até 300 ms | Janela móvel de 5 min; condição por 1 min | `warning` |
| Mainstage p95 latency above 500 ms | p95 acima de 500 ms | Janela móvel de 5 min; condição por 5 min | `warning` |
| Mainstage throughput dropped | Volume atual abaixo de metade da referência | Comparação com hora anterior; condição por 10 min | `warning` |

O intervalo de avaliação do grupo e o campo `for` são diferentes: o primeiro
define a frequência de avaliação; o segundo exige que a condição permaneça
verdadeira antes de o alerta disparar.

## Detalhes

### 1. Taxa elevada de respostas HTTP 5xx

- **UID:** `mainstage-error-rate`
- **Severidade:** crítica
- **Dispara quando:** a fração de respostas 5xx da rota supera 5% na janela móvel
  de cinco minutos e existe tráfego nessa janela.
- **Persistência:** a condição deve continuar verdadeira por cinco minutos.
- **PromQL:**

```promql
(
  (
    sum(rate(app_http_requests_total{
      http_route="/live-sync/track",
      http_response_status_code=~"5.."
    }[5m]))
    /
    clamp_min(sum(rate(app_http_requests_total{
      http_route="/live-sync/track"
    }[5m])), 1e-9)
  ) > bool 0.05
)
and
(sum(rate(app_http_requests_total{
  http_route="/live-sync/track"
}[5m])) > 0)
```

**Interpretação:** erros 5xx sustentados indicam falhas no servidor ou na
dependência simulada do catálogo. O alerta não dispara apenas por ausência de
requisições.

**Investigação sugerida:**

1. Confira a taxa e os códigos HTTP no dashboard
   [Mainstage Live Sync · Operations](http://localhost:3000/d/mainstage-red/mainstage-live-sync-c2b7-operations).
2. No Loki, procure falhas do catálogo:

   ```logql
   {service_name="mainstage-live-sync"} |= "Music catalog lookup failed"
   ```

3. Copie o `trace_id` do log e procure o trace correspondente no Tempo.
   Verifique a rota HTTP e o span `catalog.lookup`.
4. Em desenvolvimento, confira se `simulate_error=true` ou
   `UPSTREAM_FAILURE_RATE` está provocando falhas intencionais.

### 2. SLO de latência abaixo de 99%

- **UID:** `mainstage-latency-slo`
- **Severidade:** aviso
- **Dispara quando:** menos de 99% das requisições da rota terminam em até
  **300 ms**, considerando os cinco minutos anteriores.
- **Persistência:** a condição deve continuar verdadeira por um minuto.
- **PromQL:**

```promql
(
  (
    sum(rate(app_http_request_duration_milliseconds_bucket{
      http_route="/live-sync/track",
      le="300"
    }[5m]))
    /
    clamp_min(sum(rate(app_http_request_duration_milliseconds_count{
      http_route="/live-sync/track"
    }[5m])), 1e-9)
  ) < bool 0.99
)
and
(sum(rate(app_http_request_duration_milliseconds_count{
  http_route="/live-sync/track"
}[5m])) > 0)
```

**Interpretação:** o limite `le="300"` representa 300 ms porque esta métrica
personalizada é registrada em milissegundos. O alerta avalia a proporção dentro
do limite do SLO, não o Apdex.

**Investigação sugerida:** compare o painel “Dentro do SLO · 300ms” com p50/p95
e a distribuição de latência. Correlacione períodos de lentidão com tráfego,
erros e traces no Tempo.

### 3. Latência p95 acima de 500 ms

- **UID:** `mainstage-high-p95-latency`
- **Severidade:** aviso
- **Dispara quando:** o p95 da rota supera **500 ms** na janela móvel de cinco
  minutos e há amostras de requisições.
- **Persistência:** a condição deve continuar verdadeira por cinco minutos.
- **PromQL:**

```promql
(
  histogram_quantile(
    0.95,
    sum by (le) (
      rate(app_http_request_duration_milliseconds_bucket{
        http_route="/live-sync/track"
      }[5m])
    )
  ) > bool 500
)
and
(sum(rate(app_http_request_duration_milliseconds_count{
  http_route="/live-sync/track"
}[5m])) > 0)
```

**Interpretação:** p95 acima do limite significa que a cauda de latência está
degradada; não significa que todas as requisições estão lentas.

**Investigação sugerida:** observe p50 e p99 para entender a extensão da
degradação. Use os traces mais lentos disponíveis para localizar em qual span
o tempo foi gasto.

### 4. Queda de throughput

- **UID:** `mainstage-throughput-drop`
- **Severidade:** aviso
- **Dispara quando:** o total de requisições nos últimos cinco minutos fica
  abaixo de 50% da média de volume por janela de cinco minutos na hora anterior.
- **Referência mínima:** a janela-base da hora anterior precisa conter mais de
  20 requisições.
- **Persistência:** a condição deve continuar verdadeira por dez minutos.
- **PromQL:**

```promql
(
  (
    (sum(increase(app_http_requests_total{
      http_route="/live-sync/track"
    }[5m])) or vector(0))
    <
    bool (
      0.5 *
      (
        sum(increase(app_http_requests_total{
          http_route="/live-sync/track"
        }[1h] offset 5m)) / 12
      )
    )
  )
  and
  (
    sum(increase(app_http_requests_total{
      http_route="/live-sync/track"
    }[1h] offset 5m)) > 20
  )
)
```

**Interpretação:** é uma comparação com o tráfego recente, não uma verificação
direta de que o processo ou o endpoint está indisponível. O divisor 12 converte
o volume da hora anterior em média por janela de cinco minutos.

**Investigação sugerida:** confira se o padrão de carga deveria estar ativo,
verifique o status do serviço API no Compose e faça uma chamada ao endpoint
`/health`. Ausência de tráfego pode ser esperada em períodos sem carga.

## Estados sem dados e erros de avaliação

Todas as regras usam:

- `noDataState: NoData`: sem amostras suficientes, o Grafana apresenta estado
  **No data**; isso não deve ser interpretado automaticamente como alerta
  disparado nem como prova de indisponibilidade.
- `execErrState: Error`: falha ao executar a consulta aparece como erro de
  avaliação e deve ser investigada separadamente.

As condições de erro, latência e p95 exigem tráfego/amostras. A regra de
throughput também exige uma referência histórica mínima. Portanto, nenhuma
delas substitui um alerta de processo indisponível ou uma probe externa.

## Notificações

O repositório provisiona as regras, mas não contém configuração de contact
points ou políticas de notificação. Assim, os estados são avaliados e podem ser
vistos no Grafana; envio por e-mail, Slack, PagerDuty ou webhook requer
configuração adicional no Grafana.
