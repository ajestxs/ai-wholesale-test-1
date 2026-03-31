# AGENTS.md

## Project purpose
This repository is a local Ohio real estate wholesaling AI system.

## Priority rules
1. Preserve working local execution first.
2. Do not replace working model IDs without checking current availability.
3. Prefer small, testable edits.
4. If modifying prompts or parsers, keep outputs structured JSON.
5. Do not assume Obsidian retrieval works unless proven by a controlled test.
6. Preserve cost efficiency: specialist agents on Sonnet, coordinator on Opus only when justified.

## Current priorities
1. Fix IE JSON parsing
2. Fix coordinator metadata inheritance
3. Prove Obsidian retrieval
4. Add batch deal runner

## Debugging guidance
- Log model names on every call
- Print parsed JSON keys for major agents
- Avoid broad rewrites when a targeted patch will do
