# Public artifact schemas

The committed JSON Schemas are generated from the same strict Pydantic models
that validate EPR artifacts at runtime:

- [`epr.v2/packet.schema.json`](epr.v2/packet.schema.json) — review packet
- [`epr.v1/decision-record.schema.json`](epr.v1/decision-record.schema.json) —
  hash-bound human decision
- [`epr.v1/issue-record.schema.json`](epr.v1/issue-record.schema.json) — promoted
  epistemic debt

Regenerate them from the repository root with:

```bash
uv run python -m epr.schema_export
```

CI or downstream checks can detect drift without writing:

```bash
uv run python -m epr.schema_export --check
```

## Import and extend

Validate an artifact with the runtime contract when Python is available:

```python
from epr.model import Packet

packet = Packet.model_validate_json(raw_json)
```

Other tools can import a committed contract with a JSON Schema reference:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$ref": "./epr.v2/packet.schema.json"
}
```

EPR records deliberately reject unknown fields. Keep local metadata in a
wrapper instead of weakening or modifying the canonical artifact:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["artifact", "extension"],
  "properties": {
    "artifact": {"$ref": "./epr.v2/packet.schema.json"},
    "extension": {"$ref": "https://example.org/my-epr-extension.schema.json"}
  },
  "additionalProperties": false
}
```

JSON Schema covers the structural contract. The Pydantic models additionally
enforce semantic invariants such as change/no-change exclusivity and trace
binding; repository decision handling separately verifies packet/decision hash
binding. Use the runtime pipeline for authoritative acceptance.
