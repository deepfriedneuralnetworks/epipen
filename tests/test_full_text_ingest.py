"""Full-text ingestion keeps canonical identity bound to retrieved bytes."""

import hashlib
import json

import pytest

from epr import ingest


def test_arxiv_pdf_keeps_canonical_id_and_binds_binary_provenance(
        monkeypatch, tmp_path):
    pdf_bytes = b"literal downloaded PDF bytes"
    extracted = "arXiv:0806.3381v2\n\nThe full paper body."
    monkeypatch.setattr(ingest, "_fetch_bytes", lambda _url: pdf_bytes)
    monkeypatch.setattr(
        ingest, "_pdf_text", lambda _value: ("Full paper title", extracted))

    result = ingest.ingest(
        "https://arxiv.org/pdf/0806.3381v2", "2026-07-18")
    raw_path = ingest.save_raw(tmp_path, result)
    provenance = json.loads(raw_path.with_suffix(".provenance.json").read_text())

    assert result.source_id == "arxiv:0806.3381"
    assert result.raw_text == extracted
    assert provenance["ref"] == "https://arxiv.org/pdf/0806.3381v2"
    assert provenance["sha256"] == hashlib.sha256(extracted.encode()).hexdigest()
    assert provenance["retrieval_sha256"] == hashlib.sha256(pdf_bytes).hexdigest()


def test_arxiv_pdf_rejects_extracted_text_without_requested_identity(monkeypatch):
    monkeypatch.setattr(ingest, "_fetch_bytes", lambda _url: b"pdf")
    monkeypatch.setattr(
        ingest, "_pdf_text", lambda _value: ("Wrong paper", "unrelated body"))

    with pytest.raises(ValueError, match="does not bind requested arXiv id"):
        ingest.ingest("https://arxiv.org/pdf/0808.1415v3", "2026-07-18")


def test_arxiv_pdf_does_not_bind_identity_from_a_late_bibliography(monkeypatch):
    monkeypatch.setattr(ingest, "_fetch_bytes", lambda _url: b"wrong pdf")
    monkeypatch.setattr(
        ingest,
        "_pdf_text",
        lambda _value: (
            "Different paper",
            ("unrelated paper body\n" * 700) + "reference arXiv:0808.1415v3",
        ),
    )

    with pytest.raises(ValueError, match="does not bind requested arXiv id"):
        ingest.ingest("https://arxiv.org/pdf/0808.1415v3", "2026-07-18")
