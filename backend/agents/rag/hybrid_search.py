import logging
import math
import re
from typing import List, Dict, Tuple
from collections import Counter

logger = logging.getLogger("rag_agent.hybrid_search")


# ================================================================
# BM25 Sparse Search Implementation
# ================================================================

class BM25:
    """
    BM25 (Okapi BM25) ranking function for sparse keyword-based search.
    Complements the dense vector search from Milvus to form a hybrid retrieval system.

    BM25 Parameters:
        k1: Term frequency saturation parameter (default 1.5)
        b:  Document length normalization (default 0.75)
    """

    def __init__(self, k1: float = 1.5, b: float = 0.75):
        self.k1 = k1
        self.b = b
        self.corpus_size = 0
        self.avg_doc_len = 0.0
        self.doc_freqs: Dict[str, int] = {}       # term -> number of docs containing it
        self.doc_lengths: List[int] = []           # length of each document
        self.term_freqs: List[Dict[str, int]] = [] # per-document term frequencies
        self.idf: Dict[str, float] = {}            # precomputed IDF values

    @staticmethod
    def _tokenize(text: str) -> List[str]:
        """Simple whitespace + punctuation tokenizer with lowercasing."""
        text = text.lower()
        tokens = re.findall(r'[a-z0-9]+', text)
        return tokens

    def fit(self, corpus: List[str]):
        """
        Fit BM25 model on a corpus of text documents.
        Computes document frequencies, term frequencies, and IDF scores.
        """
        self.corpus_size = len(corpus)
        self.doc_lengths = []
        self.term_freqs = []
        self.doc_freqs = {}

        for doc in corpus:
            tokens = self._tokenize(doc)
            self.doc_lengths.append(len(tokens))

            tf = Counter(tokens)
            self.term_freqs.append(tf)

            # Count document frequency (each unique term per document)
            for term in set(tokens):
                self.doc_freqs[term] = self.doc_freqs.get(term, 0) + 1

        self.avg_doc_len = sum(self.doc_lengths) / max(self.corpus_size, 1)

        # Precompute IDF: log((N - df + 0.5) / (df + 0.5) + 1)
        self.idf = {}
        for term, df in self.doc_freqs.items():
            self.idf[term] = math.log((self.corpus_size - df + 0.5) / (df + 0.5) + 1.0)

    def score(self, query: str) -> List[float]:
        """
        Score all documents against a query string.
        Returns a list of BM25 scores (one per document in the fitted corpus).
        """
        query_tokens = self._tokenize(query)
        scores = []

        for idx in range(self.corpus_size):
            doc_score = 0.0
            doc_len = self.doc_lengths[idx]
            tf_dict = self.term_freqs[idx]

            for term in query_tokens:
                if term not in tf_dict:
                    continue

                tf = tf_dict[term]
                idf = self.idf.get(term, 0.0)

                # BM25 formula
                numerator = tf * (self.k1 + 1)
                denominator = tf + self.k1 * (1 - self.b + self.b * (doc_len / max(self.avg_doc_len, 1)))
                doc_score += idf * (numerator / denominator)

            scores.append(doc_score)

        return scores


# ================================================================
# Reciprocal Rank Fusion (RRF)
# ================================================================

def reciprocal_rank_fusion(
    ranked_lists: List[List[Tuple[int, float]]],
    k: int = 60
) -> List[Tuple[int, float]]:
    """
    Combine multiple ranked lists using Reciprocal Rank Fusion (RRF).

    Each ranked list is a list of (doc_index, score) tuples sorted by score descending.
    RRF assigns score: sum(1 / (k + rank_i)) for each retriever where doc appears.

    Args:
        ranked_lists: List of ranked result lists. Each list contains (doc_idx, score) tuples.
        k: RRF constant (default 60, as per original paper).

    Returns:
        Fused list of (doc_index, rrf_score) tuples, sorted descending by RRF score.
    """
    rrf_scores: Dict[int, float] = {}

    for ranked_list in ranked_lists:
        for rank, (doc_idx, _score) in enumerate(ranked_list):
            if doc_idx not in rrf_scores:
                rrf_scores[doc_idx] = 0.0
            rrf_scores[doc_idx] += 1.0 / (k + rank + 1)  # rank is 0-indexed, paper uses 1-indexed

    # Sort by RRF score descending
    fused = sorted(rrf_scores.items(), key=lambda x: x[1], reverse=True)
    return fused


# ================================================================
# Hybrid Search Orchestration
# ================================================================

def hybrid_search_with_bm25(
    query: str,
    candidate_texts: List[str],
    candidate_metadata: List[Dict],
    dense_scores: List[float],
    top_k: int = 3,
    dense_weight: float = 0.6,
    sparse_weight: float = 0.4
) -> List[Dict]:
    """
    Performs hybrid search combining dense vector scores (from Milvus) with
    BM25 sparse keyword scores, fused using Reciprocal Rank Fusion.

    Args:
        query: The user's search query string.
        candidate_texts: List of text chunks from Milvus search results.
        candidate_metadata: List of dicts with metadata (category, etc.) per chunk.
        dense_scores: Cosine similarity scores from Milvus for each candidate.
        top_k: Number of top results to return.
        dense_weight: Weight for dense retrieval scores (0-1).
        sparse_weight: Weight for BM25 sparse scores (0-1).

    Returns:
        List of dicts with keys: text, category, dense_score, bm25_score, hybrid_score
    """
    if not candidate_texts:
        return []

    # 1. Compute BM25 scores
    bm25 = BM25()
    bm25.fit(candidate_texts)
    bm25_scores = bm25.score(query)

    # 2. Build ranked lists for RRF
    # Dense ranked list: (doc_idx, score) sorted by score desc
    dense_ranked = sorted(enumerate(dense_scores), key=lambda x: x[1], reverse=True)

    # Sparse ranked list: (doc_idx, score) sorted by score desc
    sparse_ranked = sorted(enumerate(bm25_scores), key=lambda x: x[1], reverse=True)

    # 3. Fuse with RRF
    fused_results = reciprocal_rank_fusion([dense_ranked, sparse_ranked], k=60)

    # 4. Build output
    results = []
    for doc_idx, rrf_score in fused_results[:top_k]:
        results.append({
            "text": candidate_texts[doc_idx],
            "category": candidate_metadata[doc_idx].get("category", ""),
            "dense_score": round(dense_scores[doc_idx], 4),
            "bm25_score": round(bm25_scores[doc_idx], 4),
            "hybrid_score": round(rrf_score, 6),
        })

    logger.info(f"Hybrid search returned {len(results)} results (dense_weight={dense_weight}, sparse_weight={sparse_weight})")
    return results
