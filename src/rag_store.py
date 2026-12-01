"""
경량 하이브리드 RAG 검색 엔진 (BM25 키워드 + NumPy 임베딩 코사인 유사도)

Streamlit Community Cloud 무료 배포 시 chromadb SQLite 빌드 오류를 피하기 위해
순수 Python + rank-bm25 + NumPy로 구현하여 빠르고 안정적인 검색을 제공합니다.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

import numpy as np
from rank_bm25 import BM25Okapi

from src.llm_client import GeminiClient


def _tokenize(text: str) -> List[str]:
    """영문·한글·수치/단위·코드(0x800, ASIL-C 등)를 보존하는 경량 토크나이저."""
    return re.findall(r"[a-z0-9_가-힣.%℃°+-]+", (text or "").lower())


class HybridRAGStore:
    """BM25 키워드 점수와 임베딩 코사인 유사도를 결합하는 하이브리드 검색기."""

    def __init__(self, cards: List[Dict], llm_client: Optional[GeminiClient] = None, use_embeddings: bool = False) -> None:
        self.cards = cards
        self.texts = [
            f"{c.get('req_id', '')} {c.get('domain', '')} {c.get('title', '')} {c.get('description', '')} {' '.join(c.get('parameters', []))}"
            for c in cards
        ]
        self.tokenized = [_tokenize(t) for t in self.texts]
        self.bm25 = BM25Okapi(self.tokenized) if self.tokenized else None

        self.embeddings: Optional[np.ndarray] = None
        if use_embeddings and llm_client is not None and self.texts:
            vecs = llm_client.embed_texts(self.texts)
            if vecs and len(vecs) == len(self.texts):
                arr = np.array(vecs, dtype=np.float32)
                norms = np.linalg.norm(arr, axis=1, keepdims=True) + 1e-9
                self.embeddings = arr / norms
        self.id_to_idx: Dict[str, int] = {c.get("req_id", ""): i for i, c in enumerate(cards)}
        self.llm_client = llm_client

    def search(
        self,
        query: str,
        top_k: int = 5,
        exclude_req_ids: Optional[set] = None,
        exclude_source_doc: Optional[str] = None,
        include_source_doc: Optional[str] = None,
        query_req_id: Optional[str] = None,
    ) -> List[Tuple[Dict, float]]:
        """질의와 가장 관련 높은 요구사항 카드 상위 top_k개를 (카드, 점수)로 반환합니다."""
        if not self.cards or self.bm25 is None:
            return []

        q_tokens = _tokenize(query)
        bm25_scores = np.array(self.bm25.get_scores(q_tokens), dtype=np.float32)
        if bm25_scores.max() > 0:
            bm25_scores = bm25_scores / bm25_scores.max()

        final_scores = bm25_scores
        if self.embeddings is not None:
            qv = None
            if query_req_id and query_req_id in self.id_to_idx:
                qv = self.embeddings[self.id_to_idx[query_req_id]]
            elif self.llm_client is not None:
                q_vec = self.llm_client.embed_texts([query])
                if q_vec:
                    arr = np.array(q_vec[0], dtype=np.float32)
                    qv = arr / (np.linalg.norm(arr) + 1e-9)
            if qv is not None:
                cos_scores = np.clip(self.embeddings @ qv, 0.0, 1.0)
                # 하이브리드 가중합 (Embedding 0.60 + BM25 0.40: 한-영 교차 의미 검색 강화)
                final_scores = 0.40 * bm25_scores + 0.60 * cos_scores

        ranked_idx = np.argsort(-final_scores)
        results: List[Tuple[Dict, float]] = []
        exclude_ids = exclude_req_ids or set()

        for idx in ranked_idx:
            card = self.cards[int(idx)]
            if card.get("req_id") in exclude_ids:
                continue
            if exclude_source_doc and card.get("source_doc") == exclude_source_doc:
                continue
            if include_source_doc and card.get("source_doc") != include_source_doc:
                continue
            score = float(final_scores[int(idx)])
            if score <= 0.0:
                continue
            results.append((card, round(score, 4)))
            if len(results) >= top_k:
                break
        return results
