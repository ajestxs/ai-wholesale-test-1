# Model Configuration

## Current working model
Primary model currently working in local tests:
- `claude-sonnet-4-5-20250929`

## Higher-end synthesis option
For final coordinator synthesis only:
- `claude-opus-4-5-20251101`

## Cost strategy
Recommended:
- specialist agents on Sonnet
- coordinator on Opus only when needed

## Notes learned during setup
- API model names must match the currently available model list exactly
- mismatched model IDs produce 404 not_found errors
- invalid / stale API key produces 401 authentication errors
- all agents should log model selection for debugging

## Recommended `_call` shape
- default model param in `_call`
- debug print for model name
- capped `max_tokens`
- error handling around API calls
- no adaptive thinking unless needed
