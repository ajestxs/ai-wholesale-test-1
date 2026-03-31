# Known Issues

## 1. Intelligence Engine console parsing
Symptom:
- IE API call succeeds, but console prints `?` for score / probability / confidence
Likely cause:
- `_parse_json()` is not reliably handling fenced JSON or extra text

## 2. Coordinator metadata consistency
Symptom:
- coordinator may invent or alter `deal_id` / timestamps instead of inheriting runtime values
Needed fix:
- enforce runtime `deal_id` and `timestamp` after parsing coordinator output

## 3. Obsidian retrieval not yet proven
Symptom:
- writes to Obsidian work, but retrieval affecting analysis is not yet verified
Needed fix:
- controlled retrieval test with a known memory file and forced citation / extraction

## 4. Environment / secret hygiene
- API key was temporarily hardcoded to stabilize local execution
- must be rotated and moved back to `.env` or environment variable after stabilization

## 5. Performance
- full sequential wave run takes several minutes
- batching and selective agent invocation should be added later
