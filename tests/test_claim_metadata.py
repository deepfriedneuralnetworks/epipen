import copy
import json
import shutil
from pathlib import Path

import pytest
from pydantic import ValidationError

from epr import kb
from epr.model import (
    BeforeAfter, ClaimDelta, LegacyPacketV1, ResolutionBeforeAfter,
    TagsBeforeAfter,
)


ROOT = Path(__file__).parent.parent
ATTENTION = ROOT / "fixtures" / "attention-wiki"
LHC = ROOT / "fixtures" / "lhc-wiki"


def test_claim_metadata_before_values_bind_exact_base_and_reject_stale_values():
    state = kb.load(ATTENTION)
    current = state.get("claim", "flash-attention-is-exact")
    after_tags = [*current.front["tags"], "audited-metadata"]
    after_resolution = {
        **current.front["resolution"],
        "summary": "An intentionally revised resolution for a unit test.",
    }
    delta = ClaimDelta(
        op="modify", claim_id=current.id,
        tags=TagsBeforeAfter(after=after_tags),
        resolution=ResolutionBeforeAfter(after=after_resolution),
        rationale="Exercise exact claim-metadata binding.",
    )

    hydrated = kb.hydrate_claim_befores(state, [delta])[0]
    assert hydrated.tags.before == current.front["tags"]
    assert hydrated.resolution.before == current.front["resolution"]

    stale_tags = delta.model_copy(update={
        "tags": TagsBeforeAfter(before=["invented"], after=after_tags),
    })
    with pytest.raises(ValueError, match=r"stale tags\.before"):
        kb.hydrate_claim_befores(state, [stale_tags])

    stale_resolution = delta.model_copy(update={
        "resolution": ResolutionBeforeAfter(
            before={"state": "invented"}, after=after_resolution),
    })
    with pytest.raises(ValueError, match=r"stale resolution\.before"):
        kb.hydrate_claim_befores(state, [stale_resolution])

    explicit_null = delta.model_copy(update={
        "tags": TagsBeforeAfter(before=None, after=after_tags),
    })
    with pytest.raises(ValueError, match=r"stale tags\.before"):
        kb.hydrate_claim_befores(state, [explicit_null])


def test_coherent_lhc_metadata_mutation_applies_only_in_temporary_kb(tmp_path):
    work = tmp_path / "lhc-wiki"
    shutil.copytree(LHC, work)
    state = kb.load(work)
    current = state.get("claim", "compact-star-survival-constrains-fast-accretion")
    after_tags = [tag for tag in current.front["tags"] if tag != "conditional"]
    after_resolution = {
        "state": "resolved",
        "summary": (
            "This synthetic mutation treats compact-star survival as an "
            "unconditional exclusion, matching its deliberately overbroad "
            "test statement."
        ),
        "open_questions": [],
        "would_resolve": "",
    }
    delta = ClaimDelta(
        op="modify", claim_id=current.id,
        statement=BeforeAfter(after=(
            "Observed white-dwarf and neutron-star lifetimes unconditionally "
            "exclude catastrophic accretion by collider-produced black holes."
        )),
        tags=TagsBeforeAfter(after=after_tags),
        resolution=ResolutionBeforeAfter(after=after_resolution),
        rationale="Keep every field internally coherent in a temporary test KB.",
    )

    hydrated = kb.hydrate_claim_befores(state, [delta])[0]
    kb.apply_claim_delta(work, hydrated)
    changed = kb.load(work).get("claim", current.id)

    assert hydrated.tags.before == current.front["tags"]
    assert hydrated.resolution.before == current.front["resolution"]
    assert "conditional" not in changed.front["tags"]
    assert changed.front["tags"] == after_tags
    assert changed.front["resolution"] == after_resolution
    assert changed.front["statement"] == delta.statement.after


def test_add_metadata_semantics_and_types_are_enforced(tmp_path):
    claim_root = tmp_path / "kb"
    (claim_root / "claims").mkdir(parents=True)
    resolution = {
        "state": "open", "summary": "New claim.",
        "open_questions": ["What would replicate it?"], "would_resolve": "A study.",
    }
    delta = ClaimDelta(
        op="add", claim_id="metadata-aware-claim",
        statement=BeforeAfter(after="A metadata-aware claim exists."),
        tags=TagsBeforeAfter(after=["metadata", "audit"]),
        resolution=ResolutionBeforeAfter(after=resolution), rationale="test",
    )

    kb.apply_claim_delta(claim_root, delta)
    added = kb.load(claim_root).get("claim", delta.claim_id)
    assert added.front["tags"] == ["metadata", "audit"]
    assert added.front["resolution"] == resolution

    with pytest.raises(ValidationError, match="add cannot have tags.before"):
        ClaimDelta(
            op="add", claim_id="false-tag-history",
            statement=BeforeAfter(after="Invalid."),
            tags=TagsBeforeAfter(before=["invented"], after=["valid"]),
            rationale="test",
        )
    with pytest.raises(ValidationError):
        TagsBeforeAfter(after=["valid", "   "])
    with pytest.raises(ValidationError):
        ResolutionBeforeAfter(after={"not_json": {1, 2}})


def test_add_claim_creates_missing_claims_directory(tmp_path):
    claim_root = tmp_path / "kb"
    claim_root.mkdir()
    assert not (claim_root / "claims").exists()
    delta = ClaimDelta(
        op="add",
        claim_id="first-archived-claim",
        statement=BeforeAfter(after="The first archived claim can be projected."),
        rationale="Recorder snapshots omit empty directories.",
    )

    touched = kb.apply_claim_delta(claim_root, delta)

    assert touched == "claims/first-archived-claim.md"
    assert (claim_root / touched).is_file()
    assert kb.load(claim_root).get("claim", delta.claim_id) is not None


def test_resolution_serialization_uses_stable_domain_then_extra_key_order(tmp_path):
    claim_root = tmp_path / "kb"
    claim_root.mkdir()
    shuffled = {
        "z_extra": "last",
        "would_resolve": "A direct check.",
        "open_questions": ["What remains?"],
        "summary": "Stable resolution ordering.",
        "state": "open",
        "a_extra": "first extra",
    }
    delta = ClaimDelta(
        op="add",
        claim_id="ordered-resolution",
        statement=BeforeAfter(after="Resolution mappings have a domain order."),
        resolution=ResolutionBeforeAfter(after=shuffled),
        rationale="Exercise deterministic YAML serialization.",
    )

    kb.apply_claim_delta(claim_root, delta)
    added = kb.load(claim_root).get("claim", delta.claim_id)
    assert added is not None
    expected_keys = [
        "state", "summary", "open_questions", "would_resolve",
        "a_extra", "z_extra",
    ]
    assert list(added.front["resolution"]) == expected_keys

    reversed_keys = {
        key: shuffled[key]
        for key in reversed(list(shuffled))
    }
    kb.apply_claim_delta(claim_root, ClaimDelta(
        op="modify",
        claim_id=delta.claim_id,
        resolution=ResolutionBeforeAfter(after=reversed_keys),
        rationale="The input object order must not change rendered YAML.",
    ))
    modified = kb.load(claim_root).get("claim", delta.claim_id)
    assert modified is not None
    assert list(modified.front["resolution"]) == expected_keys


def test_absent_metadata_stays_absent_and_frozen_v1_rejects_new_fields():
    delta = ClaimDelta(
        op="modify", claim_id="flash-attention-is-exact",
        statement=BeforeAfter(after="A revision."), rationale="test",
    )
    assert "tags" not in delta.model_dump(mode="json")
    assert "resolution" not in delta.model_dump(mode="json")
    assert TagsBeforeAfter(after=["new"]).model_dump(mode="json") == {
        "after": ["new"],
    }

    summary = json.loads((ROOT / "demo/live/clean-control/summary.json").read_text())
    observation = summary["observations"][0]
    packet_path = ROOT / "demo" / observation["packet"]
    packet = LegacyPacketV1.model_validate_json(packet_path.read_text())
    assert packet.sha256() == observation["packet_sha256"]

    downgraded = copy.deepcopy(json.loads(packet_path.read_text()))
    downgraded["deltas"][0]["tags"] = {
        "before": ["old"], "after": ["new"],
    }
    with pytest.raises(ValidationError, match="cannot be relabeled"):
        LegacyPacketV1.model_validate(downgraded)
