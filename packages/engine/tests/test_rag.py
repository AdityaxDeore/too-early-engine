from __future__ import annotations

import json
from pathlib import Path

from too_early_engine.corpus import load_corpus
from too_early_engine.embeddings import HashEmbedder, cosine
from too_early_engine.rag import (
    BM25,
    Document,
    HybridRetriever,
    chunk_text,
    collapse_by_group,
    corpus_documents,
    rrf_fuse,
    shrink_context,
)
from too_early_engine.text import estimate_tokens, tokenize


def test_rrf_rewards_agreement_between_rankers() -> None:
    scores = rrf_fuse([["a", "b", "c"], ["b", "c", "a"]], k=60)
    assert scores["b"] > scores["a"] > 0
    assert abs(scores["b"] - (1 / 62 + 1 / 61)) < 1e-12
    only_one = rrf_fuse([["x"], []])
    assert only_one == {"x": 1 / 61}


def test_bm25_ranks_matching_doc_first() -> None:
    docs = [tokenize("electric car battery range"), tokenize("online grocery delivery"), tokenize("video phone")]
    bm = BM25(docs)
    q = tokenize("battery for electric cars")
    assert bm.score(q, 0) > bm.score(q, 1) == 0
    assert bm.coverage(q, 0) == 1.0


def test_hash_embedder_is_deterministic_and_semantic_ish() -> None:
    e = HashEmbedder()
    a, b = e.embed_one("smart glasses navigation"), e.embed_one("smart glasses navigation")
    assert a == b
    assert cosine(a, e.embed_one("navigation with smart glasses")) > cosine(a, e.embed_one("grocery delivery van"))


def test_hybrid_search_finds_relevant_and_rejects_noise(demo_settings) -> None:
    corpus = load_corpus(demo_settings.seed_dir)
    retriever = HybridRetriever(corpus_documents(corpus))
    hits = collapse_by_group(retriever.search("smart glasses for navigation"))
    assert hits and hits[0].doc.title == "Google Glass"
    assert hits[0].lexical_rank is not None and hits[0].vector_rank is not None
    assert retriever.search("zzqx flurbo") == []


def test_fusion_combines_lexical_and_vector_lists() -> None:
    docs = [
        Document("1", "electric vehicle battery range", "EV"),
        Document("2", "electric scooter sharing", "Scooter"),
        Document("3", "battery recycling plant", "Recycling"),
    ]
    hits = HybridRetriever(docs, min_coverage=0.0, min_cosine=0.0).search("electric battery", k=3)
    assert hits[0].doc.id == "1"  # matches both terms in both rankers
    assert [h.score for h in hits] == sorted((h.score for h in hits), reverse=True)


def test_chunking_respects_budget_with_overlap() -> None:
    text = " ".join(f"Sentence number {i} talks about batteries and range." for i in range(30))
    chunks = chunk_text(text, max_tokens=40, overlap_sentences=1)
    assert len(chunks) > 3
    assert all(estimate_tokens(c) <= 40 + 15 for c in chunks)
    first_last = chunks[0].split(". ")[-1].rstrip(".")
    assert first_last in chunks[1]


def test_context_shrinker_stays_within_token_budget(demo_settings) -> None:
    corpus = load_corpus(demo_settings.seed_dir)
    retriever = HybridRetriever(corpus_documents(corpus), min_coverage=0.0, min_cosine=0.0)
    hits = retriever.search("electric car battery cost", k=5)
    passages = shrink_context("electric car battery cost", hits, token_budget=60)
    assert passages
    assert sum(p.tokens for p in passages) <= 60


def test_seed_files_override_builtin_and_unsourced_rows_drop(tmp_path: Path) -> None:
    rows = [
        {"name": "Sourced", "type": "startup", "year": 2001, "outcome": "failed", "summary": "s",
         "idea_tags": ["x"], "blockers": [], "source_url": "https://example.org/a", "source_title": "A"},
        {"name": "Unsourced", "type": "startup", "summary": "no url"},
        {"name": "Bad scheme", "type": "startup", "source_url": "javascript:alert(1)"},
    ]
    (tmp_path / "attempts.json").write_text(json.dumps(rows))
    corpus = load_corpus(tmp_path)
    assert corpus.origin == "seed"
    assert [a.name for a in corpus.attempts] == ["Sourced"]
    assert load_corpus(tmp_path / "missing").origin == "builtin"


def test_half_coverage_is_not_enough() -> None:
    """'video calling' must not pull in attempts that only mention video or calls."""
    retriever = HybridRetriever(corpus_documents(load_corpus()))
    names = {h.doc.title for h in collapse_by_group(retriever.search("video calling", k=24))}
    assert {"Skype", "AT&T Picturephone"} <= names
    assert not names & {"IBM Simon", "Quibi"}
    glasses = {h.doc.title for h in collapse_by_group(retriever.search("smart glasses for navigation", k=24))}
    assert {"Google Glass", "Microsoft HoloLens", "Magic Leap One"} <= glasses
