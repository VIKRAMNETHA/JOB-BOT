"""Ollama Client — detect and query local Ollama models for job application Q&A.

Usage:
    from app.llm.ollama_client import OllamaClient
    client = OllamaClient()
    if client.is_available():
        answer = client.ask("What is 2+2?", context="You are a helpful assistant.")
"""

import json
import time
from typing import Dict, Any, Optional, List
from app.utils.logger import log


try:
    import requests
except Exception:
    requests = None


class OllamaClient:
    """Client for interacting with local Ollama API."""

    def __init__(self, base_url: str = "", model: str = ""):
        from app.config.settings import settings
        self.base_url = (base_url or getattr(settings, "OLLAMA_URL", "") or "http://localhost:11434").rstrip("/")
        self.model = model or getattr(settings, "OLLAMA_MODEL", "") or "qwen3:8b"
        self._available: Optional[bool] = None
        self._models: List[str] = []

    # -- Detection -----------------------------------------------------

    def is_available(self) -> bool:
        """Check if Ollama is running locally."""
        if self._available is not None:
            return self._available
        if requests is None:
            log.warning("[OLLAMA] requests library not installed")
            self._available = False
            return False
        try:
            resp = requests.get(f"{self.base_url}/api/tags", timeout=5)
            self._available = resp.status_code == 200
            if self._available:
                data = resp.json()
                self._models = [m.get("name", m.get("model", "")) for m in data.get("models", [])]
                log.info(f"[OLLAMA] Available at {self.base_url}, models: {self._models}")
            else:
                log.warning(f"[OLLAMA] API returned status {resp.status_code}")
        except Exception as exc:
            log.warning(f"[OLLAMA] Not available at {self.base_url}: {exc}")
            self._available = False
        return self._available

    def list_models(self) -> List[str]:
        """Return list of installed models."""
        if not self.is_available():
            return []
        return self._models

    def select_model(self) -> str:
        """Pick the best available model."""
        models = self.list_models()
        if not models:
            return self.model
        # Prefer configured model if available
        if self.model in models:
            return self.model
        # Prefer larger models
        for candidate in ["qwen3:32b", "qwen3:14b", "qwen3:8b", "qwen3:4b",
                          "llama3.1:70b", "llama3.1:8b", "llama3.1",
                          "mistral:7b", "mistral",
                          "phi4", "phi3",
                          "gemma2:9b", "gemma2",
                          "deepseek-r1:8b", "deepseek-r1"]:
            for m in models:
                if candidate in m:
                    return m
        return models[0]

    # -- Querying ------------------------------------------------------

    def ask(self, prompt: str, system: str = "", model: str = "", temperature: float = 0.3) -> Dict[str, Any]:
        """Send a prompt to Ollama and return the response.

        Returns {"answer": str, "model": str, "response_time_ms": float, "error": str}
        """
        if not self.is_available():
            return {"answer": "", "model": "", "response_time_ms": 0.0, "error": "Ollama not available"}

        if requests is None:
            return {"answer": "", "model": "", "response_time_ms": 0.0, "error": "requests not installed"}

        use_model = model or self.select_model()
        payload = {
            "model": use_model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": 256,
            }
        }
        if system:
            payload["system"] = system

        start = time.time()
        try:
            resp = requests.post(f"{self.base_url}/api/generate", json=payload, timeout=60)
            elapsed = (time.time() - start) * 1000
            if resp.status_code == 200:
                data = resp.json()
                answer = data.get("response", "").strip()
                log.info(f"[OLLAMA] Response from {use_model} in {elapsed:.0f}ms")
                return {
                    "answer": answer,
                    "model": use_model,
                    "response_time_ms": elapsed,
                    "error": "",
                }
            else:
                log.warning(f"[OLLAMA] HTTP {resp.status_code}: {resp.text[:200]}")
                return {"answer": "", "model": use_model, "response_time_ms": elapsed, "error": f"HTTP {resp.status_code}"}
        except Exception as exc:
            elapsed = (time.time() - start) * 1000
            log.warning(f"[OLLAMA] Request failed: {exc}")
            return {"answer": "", "model": use_model, "response_time_ms": elapsed, "error": str(exc)}

    def ask_with_options(self, prompt: str, options: List[str], system: str = "", model: str = "") -> Dict[str, Any]:
        """Ask Ollama to pick ONE option from a list.

        Returns {"answer": str, "model": str, "response_time_ms": float, "error": str}
        """
        options_block = "\n".join(f"- {opt}" for opt in options)
        constrained_prompt = (
            f"{prompt}\n\n"
            f"Available Options:\n{options_block}\n\n"
            f"IMPORTANT: Return ONLY ONE of the available options. "
            f"No explanation. Just the option text."
        )
        result = self.ask(constrained_prompt, system=system, model=model, temperature=0.1)
        if result.get("answer"):
            # Validate answer is one of the options
            ans = result["answer"].strip()
            # Try exact match
            for opt in options:
                if opt.lower() == ans.lower():
                    result["answer"] = opt
                    return result
            # Try contains match
            for opt in options:
                if opt.lower() in ans.lower() or ans.lower() in opt.lower():
                    result["answer"] = opt
                    return result
            # If no match, return the raw answer anyway — caller will fallback
            log.warning(f"[OLLAMA] Answer '{ans}' not in options {options}")
        return result
