# Ohio Wholesale AI System

## Purpose
Build a local multi-agent Ohio real estate wholesaling system that:
- analyzes deals
- generates offers and scripts
- identifies title / rehab / pricing risk
- learns from prior deal outcomes
- uses an Obsidian vault as the durable knowledge base

## Current stack
- Python
- Anthropic API
- Claude Code / Ruflo workflow used during initial build
- Obsidian vault for durable notes and intelligence
- Main pipeline file: `src/agents.py`

## Current status
- v4 pipeline runs end-to-end locally
- API auth and model access now work
- Working model for current setup: `claude-sonnet-4-5-20250929`
- Coordinator can optionally use `claude-opus-4-5-20251101`
- Deal notes save into the Obsidian vault successfully
- Obsidian retrieval into deal decisions is not yet fully verified

## Repo / local paths
- Project root: `C:\Users\PC User\ohio-ai-wholesale`
- Obsidian vault root: `C:\Users\PC User\OneDrive\Documents\Obsidian Vault`

## Business intent
Use AI as a wholesaling operating system:
- lead intake
- motivation analysis
- underwriting
- disposition prep
- risk filtering
- follow-up planning
- long-term learning into Obsidian
