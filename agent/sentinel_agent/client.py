"""Thin httpx client for the Sentinel API.

Logs in with the agent's service account, sends the JWT as a bearer token and
transparently re-authenticates once on a 401. Payloads are camelCase to match
the API's wire format.
"""

import httpx


class ApiClient:
    def __init__(self, base_url: str, email: str, password: str, timeout: float) -> None:
        self._email = email
        self._password = password
        self._token: str | None = None
        self._client = httpx.Client(base_url=base_url, timeout=timeout)

    def close(self) -> None:
        self._client.close()

    def _login(self) -> None:
        resp = self._client.post("/auth/login", data={"username": self._email, "password": self._password})
        resp.raise_for_status()
        self._token = resp.json()["accessToken"]
        self._client.headers["Authorization"] = f"Bearer {self._token}"

    def _request(self, method: str, url: str, **kwargs) -> httpx.Response:
        if self._token is None:
            self._login()
        resp = self._client.request(method, url, **kwargs)
        if resp.status_code == httpx.codes.UNAUTHORIZED:
            self._login()
            resp = self._client.request(method, url, **kwargs)
        resp.raise_for_status()
        return resp

    def list_containers(self, app_id: str) -> list[dict]:
        return self._request("GET", f"/apps/{app_id}/containers").json()

    def list_pending_actions(self, container_id: str) -> list[dict]:
        return self._request("GET", f"/containers/{container_id}/actions", params={"status": "pending"}).json()

    def report_action(self, container_id: str, action_id: str, status: str) -> None:
        self._request("PATCH", f"/containers/{container_id}/actions/{action_id}", json={"status": status})

    def update_container(self, container_id: str, payload: dict) -> None:
        self._request("PATCH", f"/containers/{container_id}", json=payload)

    def ingest_metric(self, container_id: str, payload: dict) -> None:
        self._request("POST", f"/containers/{container_id}/metrics", json=payload)
