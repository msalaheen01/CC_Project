"""Shared Responses transport. Callers enforce their separate opt-in policies."""
import json


class ProviderError(Exception):
    """Expose only stable failure codes, never provider details."""


def request_output(*, model, instructions, content, schema, name, timeout, limit):
    try:
        import httpx2
        import openai

        with openai.OpenAI(base_url="https://api.openai.com/v1", timeout=timeout,
                           max_retries=0, http_client=httpx2.Client(
                               trust_env=False, follow_redirects=False)) as client:
            return client.responses.create(
                model=model, instructions=instructions, store=False, max_output_tokens=limit,
                input=[{"role": "user", "content": [content]}],
                text={"format": {"type": "json_schema", "name": name,
                                 "schema": schema, "strict": True}})
    except Exception as exc:
        raise ProviderError("timeout" if type(exc).__name__ == "APITimeoutError"
                            else "api_failure") from None


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError
    return dict(pairs)


def parse_output(response):
    try:
        if response.status != "completed":
            raise ProviderError("incomplete")
        parts = [p for message in response.output if message.type == "message"
                 for p in message.content]
        if any(p.type == "refusal" for p in parts):
            raise ProviderError("refusal")
        if len(parts) != 1 or parts[0].type != "output_text":
            raise ProviderError("invalid_output")
        return json.loads(parts[0].text, object_pairs_hook=unique)
    except (AttributeError, TypeError, ValueError, RecursionError):
        raise ProviderError("invalid_output") from None
