# Build History Summary

## What was completed during setup
- Installed Node, Claude Code, Git, and project dependencies on Windows
- Initialized Ruflo / Claude-oriented scaffolding
- Created local wholesaling repo and Obsidian brain concept
- Built multi-agent `src/agents.py` pipeline
- Added logging and model debug visibility
- Replaced parallel `asyncio.gather(...)` waves with sequential execution plus delays to reduce rate-limit pressure
- Fixed multiple indentation / syntax / naming bugs
- Confirmed Anthropic API connectivity with standalone test script
- Found working available model IDs and aligned them across files
- Achieved end-to-end run with `200 OK` responses across the pipeline
- Saved generated deal notes into the Obsidian vault

## Main lessons learned
- Windows PowerShell is easy to confuse with Python REPL usage; use real `.py` test files
- model names must be exact and current
- invalid env handling causes misleading auth failures
- sequential execution is slower but more stable for rate-limited local testing
- saving to Obsidian is not the same as reading from Obsidian
