# Runbook

## Local project root
`C:\Users\PC User\ohio-ai-wholesale`

## Main file
`src/agents.py`

## Current local test command
```bash
python src/agents.py
```

## What success looks like
- each wave prints and runs
- API calls return `200 OK`
- coordinator returns structured JSON
- deal note saves locally and into Obsidian vault

## Immediate debug checks
### API / model
- confirm debug print shows intended model
- confirm no 401 / 404 errors

### Parsing
- check IE parsed keys right after `_parse_json()`

### Vault write
- confirm generated markdown note exists in Obsidian path

## Post-stabilization tasks
- move API key out of code and into `.env`
- rotate exposed key
- verify Obsidian retrieval
- add batch runner
