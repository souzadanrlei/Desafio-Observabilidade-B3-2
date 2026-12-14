import base64
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request


BASE_URL = os.environ["GRAFANA_URL"].rstrip("/")
TOKEN_PATH = "/run/secrets/grafana-mcp-token"
USERNAME = os.environ["GRAFANA_ADMIN_USER"]
PASSWORD = os.environ["GRAFANA_ADMIN_PASSWORD"]
ACCOUNT_NAME = "grafana-mcp-viewer"
MCP_UID = 1000
MCP_GID = 999


def api_request(path, method="GET", body=None):
    """Faz uma chamada autenticada à API HTTP do Grafana.

    É o helper usado por provision para consultar saúde, procurar a service account
    Viewer e criar o token que será compartilhado com o container MCP.
    """
    credentials = base64.b64encode(f"{USERNAME}:{PASSWORD}".encode()).decode()
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(
        f"{BASE_URL}{path}",
        data=data,
        method=method,
        headers={
            "Authorization": f"Basic {credentials}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=5) as response:
        return json.load(response)


def provision():
    """Provisiona, de forma idempotente, a credencial Viewer consumida pelo MCP.

    Aguarda o Grafana, reutiliza um token já existente ou cria a service account e
    grava o token com permissões restritas no volume compartilhado. O Compose executa
    esta função no serviço mcp-bootstrap antes de iniciar mcp-grafana.
    """
    if os.path.isfile(TOKEN_PATH) and os.path.getsize(TOKEN_PATH) > 0:
        os.chown(TOKEN_PATH, MCP_UID, MCP_GID)
        os.chmod(TOKEN_PATH, 0o400)
        print("Grafana MCP service-account token already provisioned.")
        return

    for attempt in range(60):
        try:
            api_request("/api/health")
            break
        except (urllib.error.URLError, TimeoutError):
            if attempt == 59:
                raise
            time.sleep(2)

    query = urllib.parse.urlencode({"query": ACCOUNT_NAME})
    search = api_request(f"/api/serviceaccounts/search?{query}")
    accounts = search.get("serviceAccounts", [])
    account = next(
        (item for item in accounts if item.get("name") == ACCOUNT_NAME),
        None,
    )
    if account is None:
        account = api_request(
            "/api/serviceaccounts",
            method="POST",
            body={"name": ACCOUNT_NAME, "role": "Viewer"},
        )

    token = api_request(
        f"/api/serviceaccounts/{account['id']}/tokens",
        method="POST",
        body={"name": "mcp-grafana-viewer", "secondsToLive": 0},
    )["key"]
    with open(TOKEN_PATH, "w", encoding="utf-8") as token_file:
        token_file.write(token)
    os.chown(TOKEN_PATH, MCP_UID, MCP_GID)
    os.chmod(TOKEN_PATH, 0o400)
    print("Created Grafana MCP Viewer service-account token.")


if __name__ == "__main__":
    provision()
