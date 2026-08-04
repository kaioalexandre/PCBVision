from typing import Any

from app.core.enums import InspectionResult


class RulesEngine:
    """Evaluates rules to determine final region and PCB results."""

    def __init__(self, rules: list[dict[str, Any]] | None = None):
        self.rules = sorted(rules or [], key=lambda r: r.get("priority", 0), reverse=True)

    def evaluate_region(
        self,
        tool_results: list[dict[str, Any]],
        default_result: str,
    ) -> tuple[str, str]:
        for rule in self.rules:
            if not rule.get("enabled", True):
                continue
            if self._match_rule(rule, tool_results):
                return rule.get("result_on_match", default_result), rule.get("name", "")

        return default_result, ""

    def evaluate_pcb(
        self,
        region_results: list[dict[str, Any]],
        max_non_critical_failures: int = 0,
    ) -> tuple[str, list[str]]:
        messages: list[str] = []
        critical_nok = 0
        non_critical_nok = 0

        for region in region_results:
            result = region.get("result", "")
            if result == InspectionResult.NOK.value:
                if region.get("is_critical", False):
                    critical_nok += 1
                    messages.append(f"Falha crítica em {region.get('roi_name', '?')}")
                else:
                    non_critical_nok += 1

        if critical_nok > 0:
            return InspectionResult.NOK.value, messages

        if non_critical_nok > max_non_critical_failures:
            return InspectionResult.NOK.value, messages + [
                f"{non_critical_nok} falhas não críticas (máx: {max_non_critical_failures})"
            ]

        if any(r.get("result") == InspectionResult.REVIEW.value for r in region_results):
            return InspectionResult.REVIEW.value, messages

        if any(r.get("result") == InspectionResult.INCONCLUSIVE.value for r in region_results):
            return InspectionResult.INCONCLUSIVE.value, messages

        return InspectionResult.OK.value, messages

    def _match_rule(self, rule: dict[str, Any], tool_results: list[dict[str, Any]]) -> bool:
        expr = rule.get("expression", {})
        rule_type = expr.get("type", "")

        if rule_type == "presence_false":
            for tr in tool_results:
                if tr.get("tool_type") == "presence" and tr.get("data", {}).get("presence") == "absent":
                    return True

        if rule_type == "result_nok":
            tool_type = expr.get("tool_type")
            for tr in tool_results:
                if tr.get("tool_type") == tool_type and tr.get("result") == "NOK":
                    return True

        if rule_type == "confidence_below":
            threshold = expr.get("threshold", 0.7)
            tool_type = expr.get("tool_type", "ai_classification")
            for tr in tool_results:
                if tr.get("tool_type") == tool_type:
                    conf = tr.get("confidence")
                    if conf is not None and conf < threshold:
                        return True

        if rule_type == "diff_below":
            threshold = expr.get("threshold", 5.0)
            for tr in tool_results:
                if tr.get("tool_type") == "reference_compare":
                    diff = tr.get("data", {}).get("diff_percent", 100)
                    if diff <= threshold:
                        return True

        return False
