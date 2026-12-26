"""Hybrid retrieval: BM25 + vector search, RRF fusion, rerank, context shrink."""

from __future__ import annotations

import math
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field

from .corpus import Corpus
from .embeddings import Embedder, HashEmbedder, cosine
from .text import estimate_tokens, sentences, tokenize, truncate_to_tokens


@dataclass(frozen=True)
class Document:
    id: str
    text: str
    title: str = ""
    meta: Mapping[str, str] = field(default_factory=dict)


@dataclass
class Hit:
    doc: Document
    score: float = 0.0
    lexical_score: float = 0.0
    vector_score: float = 0.0
    coverage: float = 0.0
    lexical_rank: int | None = None
    vector_rank: int | None = None


@dataclass(frozen=True)
class Passage:
    doc_id: str
    group: str
    text: str
    tokens: int


def chunk_text(text: str, max_tokens: int = 120, overlap_sentences: int = 1) -> list[str]:
    """Sentence-aligned chunks of ~max_tokens with a small sentence overlap."""
    sents = sentences(text) or ([text] if text.strip() else [])
    chunks: list[str] = []
    current: list[str] = []
    size = 0
    for sent in sents:
        sent = truncate_to_tokens(sent, max_tokens)
        cost = estimate_tokens(sent)
        if current and size + cost > max_tokens:
            chunks.append(" ".join(current))
            current = current[-overlap_sentences:] if overlap_sentences else []
            size = sum(estimate_tokens(s) for s in current)
        current.append(sent)
        size += cost
    if current:
        chunks.append(" ".join(current))
    return chunks


class BM25:
    """Okapi BM25 over pre-tokenised documents (stdlib only)."""

    def __init__(self, docs: Sequence[Sequence[str]], k1: float = 1.5, b: float = 0.75) -> None:
        self.k1, self.b = k1, b
        self.tfs = [Counter(d) for d in docs]
        self.lengths = [len(d) for d in docs]
        self.avg_len = (sum(self.lengths) / len(docs)) if docs else 0.0
        df: Counter[str] = Counter()
        for tf in self.tfs:
            df.update(tf.keys())
        n = len(docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def score(self, query: Sequence[str], index: int) -> float:
        tf, length = self.tfs[index], self.lengths[index]
        total = 0.0
        for term in set(query):
            freq = tf.get(term, 0)
            if not freq:
                continue
            denom = freq + self.k1 * (1 - self.b + self.b * length / (self.avg_len or 1))
            total += self.idf.get(term, 0.0) * freq * (self.k1 + 1) / denom
        return total

    def coverage(self, query: Sequence[str], index: int) -> float:
        """IDF-weighted share of in-vocabulary query terms present in the doc."""
        terms = [t for t in set(query) if t in self.idf]
        weight = sum(self.idf[t] for t in terms)
        if not weight:
            return 0.0
        return sum(self.idf[t] for t in terms if t in self.tfs[index]) / weight


def rrf_fuse(rankings: Sequence[Sequence[str]], k: int = 60) -> dict[str, float]:
    """Reciprocal Rank Fusion: score(d) = sum over lists of 1 / (k + rank)."""
    scores: dict[str, float] = {}
    for ranking in rankings:
        for rank, doc_id in enumerate(ranking, start=1):
            scores[doc_id] = scores.get(doc_id, 0.0) + 1.0 / (k + rank)
    return scores


class HybridRetriever:
    def __init__(
        self,
        docs: Sequence[Document],
        embedder: Embedder | None = None,
        *,
        min_coverage: float = 0.5,  # a lexical hit must cover MORE than half the query's IDF weight
        min_cosine: float = 0.6,
    ) -> None:
        self.docs = list(docs)
        self.embedder = embedder or HashEmbedder()
        self.min_coverage, self.min_cosine = min_coverage, min_cosine
        self._tokens = [tokenize(f"{d.title} {d.text}") for d in self.docs]
        self.bm25 = BM25(self._tokens)
        self._vectors = self.embedder.embed([f"{d.title}. {d.text}" for d in self.docs]) if self.docs else []
        self._index_fallback = self._used_fallback()
        self.vector_skipped = 0  # searches that ran lexical-only because index and query embedders differed

    def _used_fallback(self) -> bool:
        return bool(getattr(self.embedder, "last_used_fallback", False))

    def search(self, query: str, k: int = 8, pool: int = 30) -> list[Hit]:
        q_tokens = tokenize(query)
        if not q_tokens or not self.docs:
            return []
        hits = {d.id: Hit(doc=d) for d in self.docs}
        lexical = []
        for i, doc in enumerate(self.docs):
            hit = hits[doc.id]
            hit.lexical_score = self.bm25.score(q_tokens, i)
            hit.coverage = self.bm25.coverage(q_tokens, i)
            if hit.lexical_score > 0:
                lexical.append(doc.id)
        lexical.sort(key=lambda d: hits[d].lexical_score, reverse=True)
        q_vec = self.embedder.embed([query])[0]
        # Index and query vectors from different embedders (provider vs hash fallback) are not
        # comparable; scoring them would rank noise, so drop to lexical-only and count it.
        vector: list[str] = []
        if self._used_fallback() == self._index_fallback:
            for doc, vec in zip(self.docs, self._vectors, strict=True):
                hits[doc.id].vector_score = cosine(q_vec, vec)
            vector = sorted(hits, key=lambda d: hits[d].vector_score, reverse=True)[:pool]
        else:
            self.vector_skipped += 1
        lexical = lexical[:pool]
        for rank, doc_id in enumerate(lexical, 1):
            hits[doc_id].lexical_rank = rank
        for rank, doc_id in enumerate(vector, 1):
            hits[doc_id].vector_rank = rank
        fused = rrf_fuse([lexical, vector])
        relevant = [
            hits[d]
            for d in fused
            if hits[d].coverage > self.min_coverage or hits[d].vector_score >= self.min_cosine
        ]
        return rerank(query, relevant, fused)[:k]


def rerank(query: str, hits: Sequence[Hit], fused: Mapping[str, float]) -> list[Hit]:
    """Blend fused rank with term coverage and an exact-phrase bonus on title/tags."""
    top = max(fused.values(), default=1.0) or 1.0
    q_norm = " ".join(tokenize(query))
    for hit in hits:
        title_norm = " ".join(tokenize(f"{hit.doc.title} {hit.doc.meta.get('tags', '')}"))
        phrase = 1.0 if q_norm and q_norm in title_norm else 0.0
        bigram = _bigram_overlap(q_norm, title_norm)
        hit.score = 0.5 * fused.get(hit.doc.id, 0.0) / top + 0.35 * hit.coverage + 0.1 * bigram + 0.05 * phrase
    return sorted(hits, key=lambda h: (-h.score, h.doc.id))


def _bigram_overlap(query: str, target: str) -> float:
    q = query.split()
    pairs = {tuple(q[i : i + 2]) for i in range(len(q) - 1)}
    if not pairs:
        return 0.0
    t = target.split()
    tpairs = {tuple(t[i : i + 2]) for i in range(len(t) - 1)}
    return len(pairs & tpairs) / len(pairs)


def collapse_by_group(hits: Sequence[Hit], key: str = "attempt_id") -> list[Hit]:
    """Keep the best-scoring chunk per group (e.g. per attempt)."""
    best: dict[str, Hit] = {}
    for hit in hits:
        group = hit.doc.meta.get(key, hit.doc.id)
        if group not in best or hit.score > best[group].score:
            best[group] = hit
    return sorted(best.values(), key=lambda h: (-h.score, h.doc.id))


def shrink_context(query: str, hits: Sequence[Hit], token_budget: int, key: str = "attempt_id") -> list[Passage]:
    """Keep the title line plus the most query-relevant sentences per hit within a budget."""
    q_terms = set(tokenize(query))
    passages: list[Passage] = []
    remaining = token_budget
    for hit in hits:
        if remaining <= 0:
            break
        header = hit.doc.title
        ranked = sorted(
            sentences(hit.doc.text),
            key=lambda s: -len(q_terms & set(tokenize(s))),
        )
        chosen = [header] if header else []
        used = estimate_tokens(header)
        for sent in ranked:
            cost = estimate_tokens(sent)
            if used + cost > remaining:
                continue
            chosen.append(sent)
            used += cost
        if used > remaining or not chosen:
            break
        text = " ".join(chosen)
        passages.append(Passage(hit.doc.id, hit.doc.meta.get(key, hit.doc.id), text, estimate_tokens(text)))
        remaining -= estimate_tokens(text)
    return passages


def corpus_documents(corpus: Corpus, chunk_tokens: int = 120) -> list[Document]:
    docs: list[Document] = []
    for attempt in corpus.attempts:
        tags = ", ".join(attempt.idea_tags)
        for i, chunk in enumerate(chunk_text(attempt.search_text(), chunk_tokens)):
            docs.append(
                Document(
                    id=f"{attempt.id}#{i}",
                    text=chunk,
                    title=attempt.name,
                    meta={"attempt_id": attempt.id, "tags": tags},
                )
            )
    return docs
