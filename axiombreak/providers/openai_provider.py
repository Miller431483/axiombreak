import os
import re
from typing import List, Optional
import httpx
from axiombreak.providers.base import LLMProvider
from axiombreak.core.ast_analyzer import ChangedFunction
from axiombreak.core.truth_table import CandidateInvariant


class OpenAIProvider(LLMProvider):
    """Generates adversarial tests and fix patches via the OpenAI Chat Completions API."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: str = "gpt-4o-mini",
        base_url: str = "https://api.openai.com/v1",
    ):
        self.api_key = api_key or os.environ.get("OPENAI_API_KEY", "")
        self.model = model
        self.base_url = base_url.rstrip("/")

    @property
    def name(self) -> str:
        return f"openai-{self.model}"

    def _call_chat_completion(self, messages: List[dict], temperature: float = 0.2) -> str:
        if not self.api_key:
            raise ValueError(
                "OPENAI_API_KEY not set. Export it or pass --provider deterministic."
            )

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": self.model,
            "messages": messages,
            "temperature": temperature,
        }

        with httpx.Client(timeout=30.0) as client:
            resp = client.post(
                f"{self.base_url}/chat/completions", headers=headers, json=payload
            )
            resp.raise_for_status()
            data = resp.json()
            return data["choices"][0]["message"]["content"]

    def _extract_code(self, text: str) -> str:
        match = re.search(r"```(?:python)?\s*\n(.*?)\n```", text, re.DOTALL)
        if match:
            return match.group(1).strip()
        return text.strip()

    def generate_counterexamples(
        self,
        changed_fn: ChangedFunction,
        invariants: List[CandidateInvariant],
        base_source: str,
        head_source: str,
    ) -> List[str]:
        if not self.api_key:
            return []

        fn_name = changed_fn.name
        inv_descriptions = "\n".join(
            [f"- {inv.category}: {inv.description}" for inv in invariants]
        )
        risk_flags = ", ".join(changed_fn.critical_risk_flags) or "None"

        system_prompt = (
            "Write a self-contained Python unittest script that tests edge cases on a "
            "modified function. Import the target function from `target_module`. "
            "Focus on inputs that worked in the base version but might break in the head version "
            "(None, empty inputs, boundary numbers, off-by-one slices). "
            "Return only valid Python code, no explanation."
        )

        user_prompt = f"""Function: {fn_name} ({changed_fn.file_path})
Risk flags: {risk_flags}

Base version:
```python
{base_source}
```

Head version:
```python
{head_source}
```

Properties to probe:
{inv_descriptions}
"""
        try:
            raw_response = self._call_chat_completion(
                [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.3,
            )
            code = self._extract_code(raw_response)
            return [code] if code else []
        except Exception:
            return []

    def generate_patch(
        self,
        changed_fn: ChangedFunction,
        failing_test_code: str,
        error_trace: str,
        base_source: str,
        head_source: str,
    ) -> Optional[str]:
        if not self.api_key:
            return None

        system_prompt = (
            "A unit test passes on the base version of a module but fails on the head version. "
            "Return the minimal corrected Python source for the head version so the test passes "
            "without reverting intentional changes."
        )

        user_prompt = f"""Function: {changed_fn.name}

Failing test:
```python
{failing_test_code}
```

Traceback:
```
{error_trace}
```

Head source:
```python
{head_source}
```

Base source:
```python
{base_source}
```
"""
        try:
            raw_response = self._call_chat_completion(
                [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.1,
            )
            return self._extract_code(raw_response)
        except Exception:
            return None
