import http from "k6/http";
import exec from "k6/execution";
import { Counter } from "k6/metrics";
import { check, sleep } from "k6";

const baseUrl = __ENV.API_URL || "http://api:8080";
const requestUrl =
  `${baseUrl}/live-sync/track?artist=Foo%20Fighters&title=Everlong`;
const injected503Responses = new Counter("injected_503_responses");

http.setResponseCallback(http.expectedStatuses(200, 503));

export const options = {
  stages: [
    { duration: "10s", target: 10 },
    { duration: "30s", target: 30 },
    { duration: "10s", target: 0 },
  ],
  thresholds: {
    http_req_duration: ["p(95)<300"],
    http_req_failed: ["rate<0.01"],
    checks: ["rate>0.99"],
  },
};

// Cada VU chama a rota Flask, que consulta o catálogo local e gera telemetria.
// Uma iteração em vinte injeta falha para produzir HTTP 503 e exercitar a
// correlação entre métricas Prometheus, logs Loki e traces Tempo.
export default function () {
  const injectFailure = exec.scenario.iterationInTest % 20 === 0;
  const response = http.get(
    injectFailure ? `${requestUrl}&simulate_error=true` : requestUrl,
    { tags: { name: "GET /live-sync/track" } },
  );
  if (injectFailure && response.status === 503) {
    injected503Responses.add(1);
  }

  check(response, {
    // Aceita HTTP 200 e a falha 503 que o próprio cenário injeta.
    "request returned expected success or injected failure": (res) =>
      res.status === 200 || res.status === 503,
    // Valida os metadados somente quando a API responde com sucesso.
    "successful response includes BPM metadata": (res) =>
      res.status !== 200 || res.json("bpm") === 158,
  });
  sleep(0.1);
}
