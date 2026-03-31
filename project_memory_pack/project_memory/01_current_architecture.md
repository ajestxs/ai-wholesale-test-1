# Current Architecture

## High-level flow
Wave 0 -> Wave 1 -> Wave 2 -> Wave 3 -> Background learning

## Wave 0
### Intelligence Engine (pre-deal)
Responsibilities:
- read vault intelligence
- pattern match against prior deals
- estimate close probability
- inject guidance into downstream agents

## Wave 1
### Hyperlocal Comps
- 0.5-mile comp preference
- Cleveland corridor / neighborhood pricing logic
- buyer demand score input

### Acquisitions
- seller motivation analysis
- call script generation
- text script generation
- negotiation angle

### Dispositions
- buyer-facing angle
- exit strategy
- buyer demand considerations

### Objection Handler
- likely seller pushbacks
- persuasion paths

### Title Risk
- probate / estate risk
- tax / foreclosure / lien risk
- days-to-close impact

## Wave 2
### Underwriting
- ARV reconciliation
- MAO / offer math
- seller justification

### Rehab Estimator
- contractor-level rehab line items
- labor / materials split
- Cleveland-specific risk flags

### Follow-Up
- touch cadence
- text / call schedule

## Wave 3
### Coordinator
- synthesizes all agent outputs
- returns GO / NO GO / NEEDS MORE INFO
- outputs risk score, buyer demand score, days-to-close, ready-to-use scripts

## Background
### Intelligence Engine (post-deal)
- updates pattern weights
- writes intelligence summaries to vault files
