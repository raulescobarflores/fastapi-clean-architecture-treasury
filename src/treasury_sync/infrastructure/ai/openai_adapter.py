import json

import httpx

from treasury_sync.domain.entities import PaymentOrder
from treasury_sync.domain.exceptions import ExternalServiceError
from treasury_sync.domain.ports import AIAnalysisOutput, DetectedAnomaly
from treasury_sync.infrastructure.ai.schemas import LLMAnomalyResponse, estimate_cost_usd
from treasury_sync.infrastructure.security.pii_masker import mask_sensitive_value


class OpenAIAdapter:
    """Real LLM adapter using OpenAI-compatible Chat Completions API with Pydantic v2 validation."""

    def __init__(
        self,
        *,
        api_key: str,
        base_url: str = "https://api.openai.com/v1",
        model: str = "gpt-4o-mini",
        timeout_seconds: float = 15.0,
    ) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout = httpx.Timeout(timeout_seconds)

    async def analyze_anomalies(self, orders: list[PaymentOrder]) -> AIAnalysisOutput:
        if not self._api_key:
            raise ExternalServiceError("AI_API_KEY is not configured for openai mode")

        # Mask PII before sending to external LLM (Ley N° 21.719)
        sanitized_orders = [
            {
                "payment_order_id": str(o.id),
                "beneficiary_name": o.beneficiary_name,
                "beneficiary_tax_id_masked": mask_sensitive_value(o.beneficiary_tax_id),
                "amount": str(o.money.amount),
                "currency": o.money.currency.value,
                "created_at": o.created_at.isoformat(),
            }
            for o in orders
        ]

        system_prompt = (
            "You are a treasury risk analyst. Identify potential duplicate payments or outlier "
            "amounts. Return strict JSON matching: "
            '{"summary": str, "anomalies": [{"payment_order_id": uuid, '
            '"anomaly_type": "POTENTIAL_DUPLICATE"|"OUTLIER_AMOUNT"|"SUSPICIOUS_PATTERN", '
            '"proposed_action": "REJECT_ORDER"|"FLAG_FOR_REVIEW", '
            '"confidence_score": 0..1, "rationale": str}]}'
        )

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.post(
                f"{self._base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self._model,
                    "response_format": {"type": "json_object"},
                    "temperature": 0.1,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": json.dumps(sanitized_orders)},
                    ],
                },
            )

        if response.status_code >= 400:
            raise ExternalServiceError(f"AI provider error ({response.status_code})")

        body = response.json()
        content = body["choices"][0]["message"]["content"]
        usage = body.get("usage", {})
        prompt_tokens = int(usage.get("prompt_tokens", 0))
        completion_tokens = int(usage.get("completion_tokens", 0))

        try:
            validated = LLMAnomalyResponse.model_validate_json(content)
        except Exception as exc:
            raise ExternalServiceError(f"AI response failed Pydantic validation: {exc}") from exc

        return AIAnalysisOutput(
            model_name=self._model,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            estimated_cost_usd=estimate_cost_usd(self._model, prompt_tokens, completion_tokens),
            summary=validated.summary,
            anomalies=[
                DetectedAnomaly(
                    payment_order_id=item.payment_order_id,
                    anomaly_type=item.anomaly_type,
                    proposed_action=item.proposed_action,
                    confidence_score=item.confidence_score,
                    rationale=item.rationale,
                )
                for item in validated.anomalies
            ],
        )
