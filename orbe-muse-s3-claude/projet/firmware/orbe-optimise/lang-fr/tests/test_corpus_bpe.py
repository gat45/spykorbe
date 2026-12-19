"""Corpus (empreinte, 90/10) et tokenizer BPE."""
from __future__ import annotations

import bpe
import corpus


def test_corpus_hash_and_split(stories):
    _, digest = corpus.load_stories()
    assert digest == corpus.EXPECTED_SHA256
    assert len(stories) == 100
    train, test = corpus.split(stories)
    assert len(train) == 90 and len(test) == 10
    assert len(set(stories)) == 100
    assert sum(len(s.encode()) for s in test) == 10558


def test_corpus_rejects_tampered_file(tmp_path):
    bad = tmp_path / "frrows"
    bad.write_bytes(b"{}")
    try:
        corpus.load_stories(bad)
    except ValueError as exc:
        assert "sha256" in str(exc)
    else:
        raise AssertionError("un corpus altere doit etre refuse")


def test_bpe_roundtrip_and_vocab(splits):
    train, test = splits
    tok = bpe.train_bpe(train, vocab_size=300)
    assert tok["vocab_size"] == 300
    assert len(tok["merges"]) == 44
    sample = test[0][:200]
    ids = bpe.encode(sample, tok)
    assert ids and all(0 <= i < tok["vocab_size"] for i in ids)
    assert bpe.decode(ids, tok) == sample
    # Les octets non vus restent representables (0..255).
    weird = "\x00\xff abc"
    assert bpe.decode(bpe.encode(weird, tok), tok) == weird


def test_bpe_compression_on_test(splits, tmp_path):
    train, test = splits
    tok = bpe.train_bpe(train, vocab_size=512)
    before = sum(len(s.encode()) for s in test)
    after = sum(len(bpe.encode(s, tok)) for s in test)
    assert before == 10558
    assert after < before  # la compression doit etre effective
    path = tmp_path / "bpe.json"
    bpe.save(tok, path)
    loaded = bpe.load(path)
    assert bpe.encode(test[0], loaded) == bpe.encode(test[0], tok)
