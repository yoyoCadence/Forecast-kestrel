import json
import os

import httpx

from .ledger import LedgerError

RESPONSES_URL = "https://api.openai.com/v1/responses"
DEFAULT_MODEL = "gpt-6.1-terra"


def input_messages(instruction, packet):
    return [
        {"role": "system", "content": instruction},
        {"role": "user", "content": json.dumps(packet, ensure_ascii=False)},
    ]


def structured_format(name, model):
    return {
        "format": {
            "type": "json_schema",
            "name": name,
            "strict": True,
            "schema": model.model_json_schema(),
        },
    }


def response_text_items(payload):
    return [
        item
        for message in payload["output"]
        if message.get("type") == "message"
        for item in message.get("content", [])
        if item.get("type") == "output_text"
    ]


def response_text(payload):
    return "".join(item["text"] for item in response_text_items(payload))


def request_response(http, request, *, operation, missing_key):
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise LedgerError(503, missing_key)
    try:
        response = http.post(
            RESPONSES_URL,
            headers={"Authorization": f"Bearer {key}"},
            json={**request, "store": False},
        )
        response.raise_for_status()
        payload = response.json()
        if not isinstance(payload, dict) or payload.get("status") != "completed":
            raise ValueError("Incomplete model response")
        return payload
    except (httpx.HTTPError, ValueError) as error:
        raise LedgerError(502, f"OpenAI did not complete {operation}") from error
