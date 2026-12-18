from collections import defaultdict
from decimal import Decimal
from statistics import mean

from treasury_sync.domain.entities import AnomalyType, PaymentOrder, ProposedAction
from treasury_sync.domain.ports import AIAnalysisOutput, DetectedAnomaly
from treasury_sync.infrastructure.ai.schemas import LLMAnomalyResponse, estimate_cost_usd


class MockAIProvider:
    """Deterministic anomaly detector for local development and automated tests."""

    MODEL_NAME = "mock-anomaly-detector-v1"

    async def analyze_anomalies(self, orders: list[PaymentOrder]) -> AIAnalysisOutput:
        raw_anomalies: list[dict] = []
        seen_keys: dict[tuple[str, Decimal, str], list[PaymentOrder]] = defaultdict(list)

        for order in orders:
            key = (order.beneficiary_tax_id, order.money.amount, order.money.currency.value)
            seen_keys[key].append(order)

        flagged_ids: set = set()
        for group in seen_keys.values():
            if len(group) > 1:
                for dup in group[1:]:
                    flagged_ids.add(dup.id)
                    raw_anomalies.append(
                        {
                            "payment_order_id": dup.id,
                            "anomaly_type": AnomalyType.POTENTIAL_DUPLICATE,
                            "proposed_action": ProposedAction.REJECT_ORDER,
                            "confidence_score": Decimal("0.920"),
                            "rationale": (
                                "Same beneficiary tax ID, amount, and currency found in another "
                                "pending payment order within the same company."
                            ),
                        }
                    )

        if len(orders) >= 3:
            avg_amount = Decimal(str(mean(float(o.money.amount) for o in orders)))
            threshold = avg_amount * Decimal("3")
            for order in orders:
                if order.id not in flagged_ids and order.money.amount >= threshold:
                    raw_anomalies.append(
                        {
                            "payment_order_id": order.id,
                            "anomaly_type": AnomalyType.OUTLIER_AMOUNT,
                            "proposed_action": ProposedAction.FLAG_FOR_REVIEW,
                            "confidence_score": Decimal("0.840"),
                            "rationale": (
                                f"Amount ({order.money.amount} {order.money.currency.value}) "
                                f"exceeds 3x the batch average ({avg_amount:.2f})."
                            ),
                        }
                    )

        summary = (
            f"Analyzed {len(orders)} pending payment order(s); "
            f"detected {len(raw_anomalies)} potential anomaly(ies)."
        )
        validated = LLMAnomalyResponse.model_validate(
            {"summary": summary, "anomalies": raw_anomalies}
        )

        prompt_tokens = max(50, len(orders) * 45)
        completion_tokens = max(30, len(validated.anomalies) * 40)
        return AIAnalysisOutput(
            model_name=self.MODEL_NAME,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            estimated_cost_usd=estimate_cost_usd(self.MODEL_NAME, prompt_tokens, completion_tokens),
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
