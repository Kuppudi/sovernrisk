"""Small Azure OpenAI chat adapter for the existing Foundry deployment."""

import json
import os
from typing import Any
from urllib.parse import quote

import httpx


class FoundryConfigurationError(RuntimeError):
    """The opt-in model call is enabled but required settings are missing."""


class FoundryInvocationError(RuntimeError):
    """Foundry failed or returned content outside the expected JSON contract."""


class FoundryChatModel:
    """Call one Azure OpenAI deployment using the existing httpx dependency."""

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None) -> None:
        self.transport = transport
        self.inference_verified = False

    @property
    def enabled(self) -> bool:
        return os.getenv("RFP_FOUNDRY_ENABLED", "false").strip().lower() in {"1", "true", "yes"}

    def status(self) -> dict[str, Any]:
        endpoint = os.getenv("AZURE_OPENAI_ENDPOINT", "").strip()
        deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT", "").strip()
        api_key = os.getenv("AZURE_OPENAI_API_KEY", "").strip()
        configured = bool(endpoint and deployment and api_key)
        return {
            "enabled": self.enabled,
            "configured": configured,
            "endpoint_configured": bool(endpoint),
            "deployment": deployment or None,
            "api_key_present": bool(api_key),
            "inference_verified": self.inference_verified,
        }

    async def complete_json(self, system_prompt: str, payload: dict[str, Any]) -> dict[str, Any]:
        endpoint = os.getenv("AZURE_OPENAI_ENDPOINT", "").strip().rstrip("/")
        deployment = os.getenv("AZURE_OPENAI_DEPLOYMENT", "").strip()
        api_key = os.getenv("AZURE_OPENAI_API_KEY", "").strip()
        api_version = os.getenv("AZURE_OPENAI_API_VERSION", "2024-10-21").strip()
        if not all((endpoint, deployment, api_key, api_version)):
            raise FoundryConfigurationError(
                "RFP Foundry drafting is enabled but endpoint, deployment, API version, or API key is missing."
            )

        url = (
            f"{endpoint}/openai/deployments/{quote(deployment, safe='')}/chat/completions"
            f"?api-version={quote(api_version, safe='')}"
        )
        request = {
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
            ],
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
        }
        try:
            async with httpx.AsyncClient(transport=self.transport, timeout=45) as client:
                response = await client.post(url, headers={"api-key": api_key}, json=request)
                response.raise_for_status()
                content = response.json()["choices"][0]["message"]["content"]
                result = json.loads(content)
        except (httpx.HTTPError, KeyError, IndexError, TypeError, json.JSONDecodeError) as error:
            # Avoid returning provider response bodies, prompts, or credentials to clients/logs.
            raise FoundryInvocationError("Foundry drafting request failed or returned invalid JSON.") from error
        if not isinstance(result, dict):
            raise FoundryInvocationError("Foundry drafting response must be a JSON object.")
        self.inference_verified = True
        return result
