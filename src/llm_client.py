"""
Gemini API 공통 클라이언트 (google-genai) + 로컬 해시 캐싱 + 토큰 사용량 추적

특징:
- .env 또는 Streamlit Secrets에서 GEMINI_API_KEY / GEMINI_MODEL 자동 로드
- JSON 출력 모드(application/json) + 자동 파싱 및 재시도(Exponential Backoff)
- 동일 요청(모델 + 프롬프트)은 output/cache/ 에 캐싱해 0초·0원으로 즉시 반환
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from google import genai
from google.genai import types

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_CACHE_DIR = BASE_DIR / "data" / "cache"


def _load_env() -> None:
    """프로젝트 루트의 .env 파일을 로드합니다."""
    env_path = BASE_DIR / ".env"
    if env_path.exists():
        load_dotenv(dotenv_path=env_path, override=False)


def _get_secret(key: str, default: str = "") -> str:
    """환경변수(.env)를 우선 조회하고, 없으면 Streamlit Community Cloud st.secrets에서 폴백 조회합니다."""
    val = os.getenv(key, "").strip()
    if val:
        return val
    try:
        import streamlit as st

        if key in st.secrets:
            return str(st.secrets[key]).strip()
    except Exception:
        pass
    return default


class GeminiClient:
    """로컬 캐싱과 구조화 JSON 출력을 지원하는 Gemini API 래퍼."""

    def __init__(
        self,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        cache_dir: Optional[Path] = None,
        use_cache: bool = True,
    ) -> None:
        _load_env()
        self.api_key = (api_key or _get_secret("GEMINI_API_KEY")).strip()
        if not self.api_key or self.api_key == "your_gemini_api_key_here":
            raise ValueError(
                "GEMINI_API_KEY가 설정되지 않았습니다. bms-crs-poc/.env 또는 Streamlit Secrets에 API 키를 입력해 주세요."
            )
        self.model = (model or _get_secret("GEMINI_MODEL", "gemini-3.8-flash")).strip()
        self.client = genai.Client(api_key=self.api_key)
        self.cache_dir = Path(cache_dir) if cache_dir else DEFAULT_CACHE_DIR
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.use_cache = use_cache

        # 실행 중 API 호출 및 토큰 통계 (Thinking 토큰 포함)
        self.stats: Dict[str, int] = {
            "api_calls": 0,
            "cache_hits": 0,
            "prompt_tokens": 0,
            "output_tokens": 0,
            "thoughts_tokens": 0,
        }

    def _cache_key(self, namespace: str, model: str, system_instruction: str, prompt: str) -> str:
        payload = f"{namespace}||{model}||{system_instruction}||{prompt}"
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]

    def _read_cache(self, key: str) -> Optional[Any]:
        if not self.use_cache:
            return None
        path = self.cache_dir / f"{key}.json"
        if path.exists():
            try:
                self.stats["cache_hits"] += 1
                return json.loads(path.read_text(encoding="utf-8"))
            except Exception:
                return None
        return None

    def _write_cache(self, key: str, data: Any) -> None:
        if not self.use_cache:
            return
        path = self.cache_dir / f"{key}.json"
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    @staticmethod
    def _extract_json(raw_text: str) -> Any:
        """LLM 응답에서 코드펜스 등을 제거하고 안전하게 JSON 객체를 파싱합니다."""
        text = (raw_text or "").strip()
        if text.startswith("```"):
            text = re.sub(r"^```(?:json)?\s*", "", text)
            text = re.sub(r"\s*```$", "", text)
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            # 앞뒤 부가 텍스트가 섞인 경우 첫 { 또는 [ 부터 마지막 } 또는 ] 까지 추출
            start_obj, start_arr = text.find("{"), text.find("[")
            starts = [s for s in (start_obj, start_arr) if s != -1]
            if not starts:
                raise
            start = min(starts)
            end = max(text.rfind("}"), text.rfind("]"))
            return json.loads(text[start : end + 1])

    def generate_json(
        self,
        prompt: str,
        system_instruction: str = "",
        namespace: str = "general",
        model_override: Optional[str] = None,
        temperature: float = 0.1,
        thinking_budget: Optional[int] = 512,
        max_retries: int = 3,
    ) -> Any:
        """Gemini API를 호출해 JSON 응답을 반환합니다(로컬 캐싱 + Thinking 예산 제한 + 재시도 내장)."""
        target_model = model_override or self.model
        key = self._cache_key(namespace, target_model, system_instruction, prompt)
        cached = self._read_cache(key)
        if cached is not None:
            return cached

        cfg_kwargs: Dict[str, Any] = {
            "system_instruction": system_instruction or None,
            "response_mime_type": "application/json",
            "temperature": temperature,
        }
        if thinking_budget is not None:
            cfg_kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=thinking_budget)
        config = types.GenerateContentConfig(**cfg_kwargs)

        last_err: Optional[Exception] = None
        for attempt in range(1, max_retries + 1):
            try:
                resp = self.client.models.generate_content(
                    model=target_model,
                    contents=prompt,
                    config=config,
                )
                self.stats["api_calls"] += 1
                usage = getattr(resp, "usage_metadata", None)
                if usage:
                    self.stats["prompt_tokens"] += getattr(usage, "prompt_token_count", 0) or 0
                    self.stats["output_tokens"] += getattr(usage, "candidates_token_count", 0) or 0
                    self.stats["thoughts_tokens"] += getattr(usage, "thoughts_token_count", 0) or 0

                parsed = self._extract_json(resp.text or "{}")
                self._write_cache(key, parsed)
                return parsed
            except Exception as e:
                last_err = e
                # 일부 모델이 thinking_budget 미지원 시 thinking_config 제거 후 재시도
                if "thinking" in str(e).lower() and "thinking_config" in cfg_kwargs:
                    cfg_kwargs.pop("thinking_config", None)
                    config = types.GenerateContentConfig(**cfg_kwargs)
                if attempt < max_retries:
                    time.sleep(1.5 * attempt)

        raise RuntimeError(f"Gemini JSON 호출 실패 ({target_model}): {last_err}")

    def embed_texts(self, texts: List[str], model: str = "gemini-embedding-001") -> Optional[List[List[float]]]:
        """텍스트 리스트를 임베딩 벡터로 변환합니다(.npz float16 경량 캐싱 지원, 실패 시 None)."""
        if not texts:
            return []
        import numpy as np

        cache_key = self._cache_key("embed", model, "", "||".join(texts))
        npz_path = self.cache_dir / f"{cache_key}.npz"
        if self.use_cache and npz_path.exists():
            try:
                self.stats["cache_hits"] += 1
                arr = np.load(str(npz_path))["embeddings"].astype(np.float32)
                return arr.tolist()
            except Exception:
                pass

        # 구버전 대용량 JSON 임베딩 캐시가 있으면 읽어 .npz(float16)로 자동 경량화
        json_path = self.cache_dir / f"{cache_key}.json"
        if self.use_cache and json_path.exists():
            try:
                self.stats["cache_hits"] += 1
                vecs = json.loads(json_path.read_text(encoding="utf-8"))
                np.savez_compressed(str(npz_path), embeddings=np.array(vecs, dtype=np.float16))
                json_path.unlink(missing_ok=True)
                return vecs
            except Exception:
                pass

        try:
            vectors: List[List[float]] = []
            batch_size = 50
            for i in range(0, len(texts), batch_size):
                chunk = texts[i : i + batch_size]
                resp = self.client.models.embed_content(model=model, contents=chunk)
                for emb in resp.embeddings:
                    vectors.append(list(emb.values))
            if self.use_cache:
                np.savez_compressed(str(npz_path), embeddings=np.array(vectors, dtype=np.float16))
            return vectors
        except Exception:
            return None
