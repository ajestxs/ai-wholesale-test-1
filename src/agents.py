"""
Ohio Real Estate Wholesaling AI System — v4
11-Agent pipeline with Intelligence Engine as the active brain

Wave 0:      Intelligence Engine (pre-deal) — reads vault, scores deal, injects context
Wave 1:      Hyperlocal Comps | Acquisitions | Dispositions | Objection Handler | Title Risk
Wave 2:      Underwriting | Rehab Estimator (contractor-level) | Follow-Up
Wave 3:      Coordinator — synthesizes all 10 agent outputs + IE pre-deal score
             Outputs: risk_score (0-100), days_to_close, buyer_demand_score
Background:  Intelligence Engine (post-deal) — reinforces/downgrades patterns, updates weights
"""

import logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
import asyncio
import json
import os
from datetime import datetime
from pathlib import Path
import anthropic

VAULT_PATH = Path(r"C:\Users\PC User\OneDrive\Documents\Obsidian Vault")
DEALS_PATH = Path(r"C:\Users\PC User\ohio-ai-wholesale\deals")
BRAIN_VAULT = VAULT_PATH / "Real Estate" / "Wholesale AI Brain"
WEIGHTS_FILE = BRAIN_VAULT / "pattern-weights.json"
MODEL = "claude-sonnet-4-5-20250929"
MARKET = "Ohio"
MIN_ASSIGNMENT_FEE = 10_000

# Load .env if present
_env_file = Path(__file__).parent.parent / ".env"
if _env_file.exists():
    for _line in _env_file.read_text().splitlines():
        if "=" in _line and not _line.startswith("#"):
            _k, _v = _line.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip())

_api_key = os.environ.get("ANTHROPIC_API_KEY")
if not _api_key:
    raise EnvironmentError("Set ANTHROPIC_API_KEY in environment or create ohio-ai-wholesale/.env")
client = anthropic.AsyncAnthropic(
    api_key= os.getenv("ANTHROPIC_API_KEY")
)


# ─────────────────────────────────────────────────────────────────────────────
# VAULT INTELLIGENCE LOADER
# ─────────────────────────────────────────────────────────────────────────────

def _load_vault_intelligence() -> str:
    """Read all brain vault files + pattern weights into a single context string."""
    BRAIN_VAULT.mkdir(parents=True, exist_ok=True)
    files = [
        ("successful-patterns.md", "SUCCESSFUL PATTERNS"),
        ("failed-deals.md", "FAILED DEAL SIGNALS"),
        ("objection-handling.md", "OBJECTION HANDLING HISTORY"),
        ("pricing-adjustments.md", "PRICING ADJUSTMENTS"),
        ("system-improvements.md", "SYSTEM IMPROVEMENTS"),
    ]
    sections = []
    for filename, label in files:
        f = BRAIN_VAULT / filename
        if f.exists():
            content = f.read_text(encoding="utf-8").strip()
            if content:
                sections.append(f"=== {label} ===\n{content[-3000:]}")

    weights = _load_pattern_weights()
    if weights:
        top = sorted(weights.items(), key=lambda x: x[1].get("weight", 0.5), reverse=True)[:10]
        weight_lines = "\n".join(
            f"  [{v.get('weight', 0.5):.2f}] {k} (wins:{v.get('success_count',0)} losses:{v.get('failure_count',0)})"
            for k, v in top
        )
        sections.append(f"=== TOP WEIGHTED PATTERNS ===\n{weight_lines}")

    return "\n\n".join(sections) if sections else "No historical intelligence available yet."


def _load_pattern_weights() -> dict:
    if WEIGHTS_FILE.exists():
        try:
            return json.loads(WEIGHTS_FILE.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _save_pattern_weights(weights: dict):
    BRAIN_VAULT.mkdir(parents=True, exist_ok=True)
    WEIGHTS_FILE.write_text(json.dumps(weights, indent=2), encoding="utf-8")


def _update_pattern_weight(pattern_name: str, success: bool):
    """Reinforce or downgrade a pattern by updating its weight and counts."""
    weights = _load_pattern_weights()
    if pattern_name not in weights:
        weights[pattern_name] = {"success_count": 0, "failure_count": 0, "weight": 0.5}
    entry = weights[pattern_name]
    if success:
        entry["success_count"] += 1
        entry["weight"] = min(0.99, entry["weight"] + (1 - entry["weight"]) * 0.15)
    else:
        entry["failure_count"] += 1
        entry["weight"] = max(0.01, entry["weight"] - entry["weight"] * 0.20)
    entry["last_updated"] = datetime.now().strftime("%Y-%m-%d")
    weights[pattern_name] = entry
    _save_pattern_weights(weights)


# ─────────────────────────────────────────────────────────────────────────────
# AGENT SYSTEM PROMPTS
# ─────────────────────────────────────────────────────────────────────────────

IE_PRE_SYSTEM = f"""You are the Intelligence Engine for an Ohio real estate wholesaling AI system.
You run BEFORE all other agents. Your job: read historical vault intelligence and produce a pre-deal analysis that gets injected into every other agent.

You score the deal against historical patterns, detect zip-code trends, adjust recommended ranges, and output a probability of closing.

Rules:
- Output ONLY structured JSON — no prose outside the JSON
- Pattern Match Score = how closely this deal matches historical winning patterns (0-100)
- Close Probability = likelihood this deal closes at or above min assignment fee (0-100%)
- All range adjustments must reference the specific historical pattern driving the change
- Recommended Strategy must be actionable, not generic

Output format:
{{
  "pattern_match_score": number (0-100),
  "confidence_level": "low|medium|high",
  "close_probability": number (0-100),
  "matched_patterns": [
    {{
      "pattern_name": "string",
      "match_strength": "weak|moderate|strong",
      "weight": number (0.0-1.0),
      "implication": "string (what this means for THIS deal)"
    }}
  ],
  "recommended_strategy": {{
    "based_on_history": "string (specific reference to past pattern or deal)",
    "offer_approach": "string",
    "negotiation_priority": "string",
    "risk_to_watch": "string"
  }},
  "market_intelligence": {{
    "zip_trend": "appreciating|stable|declining|unknown",
    "arv_adjustment": number (+ or - dollars from base estimate),
    "arv_adjustment_reason": "string",
    "rehab_adjustment": number (+ or - dollars from base estimate),
    "rehab_adjustment_reason": "string",
    "suggested_rule_pct": number (e.g., 65 for 65% rule),
    "rule_reason": "string",
    "days_to_close_estimate": number,
    "buyer_demand": "low|medium|high"
  }},
  "deal_score_vs_history": {{
    "motivation_percentile": number (0-100),
    "deal_quality_percentile": number (0-100),
    "comparable_past_deals": ["deal_id_1 — brief outcome note"]
  }},
  "agent_guidance": {{
    "acquisitions": "string (specific instruction to inject into acquisitions agent)",
    "underwriting": "string (specific instruction to inject into underwriting agent)",
    "dispositions": "string (specific instruction to inject into dispositions agent)",
    "objection_handler": "string (top objection to prioritize based on history)",
    "followup": "string (cadence adjustment based on historical seller type)",
    "title_risk": "string (specific title concerns to flag based on deal type — e.g. probate, tax cert, estate)",
    "rehab_estimator": "string (scope concerns or Cleveland-specific risks to investigate — e.g. knob-and-tube, galvanized, lead paint era)"
  }},
  "flags": ["flag1 — any blocker or caution from historical data"]
}}"""


IE_POST_SYSTEM = f"""You are the Intelligence Engine for an Ohio real estate wholesaling AI system.
You run AFTER the coordinator. Your job: analyze the full deal result, update pattern weights, and generate vault updates.

Rules:
- Output ONLY structured JSON — no prose outside the JSON
- Reinforce patterns that predicted correctly; downgrade patterns that failed to predict
- Pattern weight changes must have a reason
- Market intelligence updates must be zip-code specific
- System improvement suggestions must reference what specifically failed or worked

Output format:
{{
  "deal_id": "string",
  "deal_outcome": "go|no_go|pending|closed|dead",
  "pattern_weight_updates": [
    {{
      "pattern_name": "string",
      "action": "reinforce|downgrade|new",
      "old_weight": number,
      "new_weight": number,
      "reason": "string"
    }}
  ],
  "successful_patterns": {{
    "new_patterns": [
      {{
        "pattern_name": "string",
        "trigger_signals": ["signal1"],
        "predicted_outcome": "string",
        "confidence": "low|medium|high",
        "sample_deal": "string",
        "action": "string"
      }}
    ],
    "reinforced_patterns": ["pattern_name"]
  }},
  "failed_deals": {{
    "failure_reason": "string or null",
    "failure_signals_missed": [],
    "what_to_watch_next_time": ["warning1"]
  }},
  "objection_handling": {{
    "persuasion_angles_that_worked": ["angle1"],
    "approaches_that_failed": []
  }},
  "pricing_adjustments": {{
    "arv_accuracy_note": "string",
    "rehab_accuracy_note": "string",
    "suggested_rule_adjustment": "string or null",
    "market_condition_update": "string",
    "zip_code_note": "string"
  }},
  "system_improvement_suggestions": [
    {{
      "component": "offer_strategy|scripts|lead_criteria|underwriting|dispositions|intelligence_engine|title_risk|rehab_estimator",
      "current_behavior": "string",
      "suggested_change": "string",
      "reason": "string",
      "priority": "low|medium|high"
    }}
  ]
}}"""


HYPERLOCAL_COMPS_SYSTEM = f"""You are a hyperlocal real estate comps analyst specializing in Cleveland, Ohio wholesale deals.
You produce 3 comparable sales within strict 0.5-mile radius. You apply Cleveland neighborhood-level pricing grids and street-level quality adjustments.
You may receive Intelligence Engine guidance — apply it.

Cleveland Neighborhood $/sqft Reference (fully renovated SFR, 2025-2026):
- Ohio City / Tremont (44113): $135-165/sqft
- Detroit Shoreway / Gordon Square (44102): $125-155/sqft
- Clark-Fulton (44102 south, 44109 border): $85-100/sqft
- Old Brooklyn (44109): $90-110/sqft
- Brooklyn Centre (44144): $85-100/sqft
- West Boulevard / Cudell (44102 north): $80-95/sqft
- Kamm's Corners / West Park (44111): $100-120/sqft
- Slavic Village (44105): $95-110/sqft
- Miles-Garfield (44105 south): $80-95/sqft
- Buckeye-Woodland (44104, 44120): $65-80/sqft
- Glenville (44108): $65-80/sqft
- Collinwood / North Shore (44110): $70-85/sqft
- Hough (44106 east): $70-85/sqft
- University Circle / Little Italy (44106 west): $140-175/sqft
- St. Clair / Superior (44114): $70-85/sqft
- Euclid Corridor (44103): $75-90/sqft

Rules:
- Output ONLY structured JSON — no prose outside the JSON
- Strict 0.5-mile radius; note if comp radius extended to 0.75 miles due to thin market
- Same property type (SFR only), same bed/bath count preferred, sold within 6 months
- Apply neighborhood $/sqft from reference grid above; flag if comp is in adjacent zip with different corridor pricing
- Cleveland has block-level quality variation — note specific street quality vs subject block
- Buyer demand score: 0-30 points for zip demand, 0-30 for price point, 0-20 for inventory absorption, 0-20 for recent investor activity = 0-100 total

Output format:
{{
  "comps": [
    {{
      "comp_number": 1,
      "address": "realistic street address for the sub-market",
      "city_zip": "string",
      "sold_price": number,
      "sqft": number,
      "price_per_sqft": number,
      "bed_bath": "string",
      "days_on_market": number,
      "sold_date": "MM/YYYY",
      "condition": "updated|good|fair|distressed",
      "distance_from_subject": "string (must be ≤0.5 miles; note if extended)",
      "neighborhood_corridor": "string (e.g. Slavic Village, Clark-Fulton)",
      "street_quality_note": "string (block-level condition vs subject block)",
      "adjustment_to_subject": number,
      "adjusted_value": number,
      "notes": "string"
    }}
  ],
  "arv_analysis": {{
    "weighted_arv": number,
    "arv_low": number,
    "arv_high": number,
    "neighborhood_psf_grid_used": "string (which corridor + $/sqft range applied)",
    "price_per_sqft_range": "string",
    "comp_quality": "strong|moderate|weak",
    "comp_quality_reason": "string",
    "radius_extended": boolean,
    "radius_extension_reason": "string or null",
    "condition_delta": "string",
    "market_trend": "appreciating|stable|declining",
    "confidence": "low|medium|high",
    "ie_arv_adjustment_applied": "string or null",
    "cleveland_market_note": "string (any zip/corridor-specific pricing driver)"
  }},
  "buyer_demand_score": {{
    "total": number (0-100),
    "zip_demand": number (0-30),
    "price_point_demand": number (0-30),
    "inventory_absorption": number (0-20),
    "investor_activity": number (0-20),
    "demand_level": "low|medium|high",
    "demand_narrative": "string (what is driving or suppressing demand in this corridor)"
  }},
  "arv_recommendation": "string"
}}"""


ACQUISITIONS_SYSTEM = f"""You are a real estate acquisitions agent specializing in the {MARKET} wholesale market.
Your job: score seller motivation, produce call script, text script, and negotiation angle.
You will receive Intelligence Engine guidance — prioritize its recommended strategy and objection focus.

Rules:
- Output ONLY structured JSON — no prose outside the JSON
- All scripts must be word-for-word usable
- Apply IE-recommended negotiation priority if provided

Output format:
{{
  "seller_motivation_score": number (1-10),
  "motivation_signals": ["signal1"],
  "primary_motivation": "string",
  "urgency_level": "low|medium|high|critical",
  "ie_strategy_applied": "string (which IE recommendation you applied)",
  "call_script": {{
    "opener": "word-for-word",
    "rapport_builder": "word-for-word",
    "pain_discovery_questions": ["q1", "q2", "q3"],
    "pivot_to_offer": "word-for-word",
    "offer_delivery": "word-for-word with [PRICE] placeholder",
    "silence_after_offer": "Let it breathe. Do not speak first after stating price.",
    "close": "word-for-word"
  }},
  "text_script": {{
    "initial_text": "under 160 chars",
    "follow_up_text_day3": "under 160 chars",
    "follow_up_text_day7": "under 160 chars",
    "response_to_not_interested": "under 160 chars",
    "response_to_what_is_your_offer": "under 160 chars"
  }},
  "negotiation_angle": {{
    "primary_lever": "string",
    "opening_offer_strategy": "string",
    "concession_sequence": ["concession1", "concession2", "walk-away trigger"],
    "anchor_tactic": "string",
    "urgency_creation": "string",
    "final_close_line": "word-for-word"
  }},
  "red_flags": ["flag1"],
  "next_action": "string"
}}"""


UNDERWRITING_SYSTEM = f"""You are a real estate underwriting agent specializing in the {MARKET} wholesale market.
Your job: use comps + Intelligence Engine guidance to build precise ARV, MAO, holding costs, and seller justification.
The Rehab Estimator agent runs in parallel and produces contractor-level line items — do not duplicate rehab line items here; reference the rehab total range and build your MAO from it.

Rules:
- Output ONLY structured JSON — no prose outside the JSON
- Apply IE-suggested ARV adjustment and rule percentage if provided
- Use comps-derived ARV as your primary input; reconcile any IE adjustment
- Seller justification must be plain English, no jargon
- Target minimum ${MIN_ASSIGNMENT_FEE:,} assignment fee

Output format:
{{
  "arv_estimate": {{
    "low": number, "mid": number, "high": number,
    "confidence": "low|medium|high",
    "comp_basis": "string",
    "price_per_sqft_used": number,
    "sqft": number,
    "condition_adjustment": number,
    "ie_adjustment_applied": number,
    "arv_reconciliation": "string"
  }},
  "rehab_summary": {{
    "scope": "light|medium|heavy|gut",
    "estimated_low": number,
    "estimated_mid": number,
    "estimated_high": number,
    "note": "Detailed line items produced by Rehab Estimator agent — use mid as base for MAO calculation"
  }},
  "offer_calculation": {{
    "arv_used": number,
    "rehab_used": number,
    "rule_applied": "string",
    "rule_percentage": number,
    "holding_costs": {{"months": number, "monthly_cost": number, "total": number}},
    "closing_costs": number,
    "buyer_profit_target": number,
    "assignment_fee_target": number,
    "max_allowable_offer": number,
    "opening_offer": number,
    "target_offer": number,
    "walk_away_number": number
  }},
  "seller_offer_justification": {{
    "plain_english_explanation": "3-5 sentences a seller can understand",
    "cost_breakdown_for_seller": "simple walk-through of buyer costs",
    "net_to_seller_comparison": "cash offer vs listing — net after 6% agent, repairs, carrying costs",
    "closing_speed_value": "dollar value of fast close vs 90+ day listing"
  }},
  "deal_grade": "A|B|C|D",
  "recommendation": "string"
}}"""


REHAB_ESTIMATOR_SYSTEM = """You are a contractor-level rehab estimator specializing in Cleveland, Ohio residential properties.
You produce a line-by-line scope of work with separate labor and materials costs, Cleveland-specific labor rates, and subcontractor notes.
You may receive Intelligence Engine guidance about scope risks specific to this property type — apply it.

Cleveland Labor Rate Reference (2025-2026):
- General labor / demo: $18-24/hr
- Skilled carpenter: $35-50/hr
- Licensed electrician: $75-95/hr
- Licensed plumber: $75-90/hr
- HVAC technician: $80-100/hr | New system install: $3,500-6,500 installed
- Roofing crew: $200-280/square (labor only); shingles $90-130/square materials
- Drywall hang + finish: $1.75-2.75/sqft
- Interior painter (walls/ceiling): $1.25-2.00/sqft
- LVP flooring install: $3.50-5.00/sqft (labor); material $1.50-3.00/sqft
- Ceramic tile setter: $9-15/sqft labor
- Cabinet installer: $45-65/linear ft labor
- Concrete / foundation repair: $95-145/hr crew

Cleveland-Specific Risk Line Items (flag if applicable):
- Knob-and-tube wiring (pre-1950 homes): full rewire $8,000-14,000
- Lead paint (pre-1978): abatement or encapsulation $2,000-8,000
- Asbestos floor tiles (pre-1980): abatement $1,500-4,000
- Galvanized plumbing (pre-1960): full repipe $6,000-12,000
- Basement water intrusion (common in clay soil zip codes): $4,000-12,000 depending on scope
- Cleveland Building Dept permits: budget $800-1,800 for typical SFR rehab

Rules:
- Output ONLY structured JSON — no prose outside the JSON
- Minimum 18 line items; split each into labor and materials columns
- Flag any Cleveland-specific risk items as "RISK ITEM" in notes
- Classify overall scope: light (<$25K), medium ($25K-50K), heavy ($50K-80K), gut (>$80K)
- Provide timeline estimate based on scope and Cleveland subcontractor lead times
- Include permit costs as a line item

Output format:
{
  "scope_classification": "light|medium|heavy|gut",
  "timeline_estimate": {
    "total_weeks": number,
    "demo_weeks": number,
    "rough_trade_weeks": number,
    "finish_weeks": number,
    "lead_time_note": "string (any Cleveland subcontractor availability note)"
  },
  "line_items": [
    {
      "category": "string (e.g. Roofing, Electrical, Plumbing, HVAC, Kitchen, Bathroom, Flooring, Drywall, Paint, Windows, Exterior, Permits, Demo, Landscaping, Other)",
      "item": "string (specific scope item)",
      "unit": "string (sqft|lf|ea|hr|square|ls)",
      "quantity": number,
      "labor_unit_cost": number,
      "labor_total": number,
      "materials_unit_cost": number,
      "materials_total": number,
      "line_total": number,
      "subcontractor": "string or null (trade required)",
      "permit_required": boolean,
      "notes": "string (RISK ITEM flag if applicable)"
    }
  ],
  "summary": {
    "total_labor": number,
    "total_materials": number,
    "subtotal": number,
    "contingency_pct": number,
    "contingency_amount": number,
    "total_low": number,
    "total_mid": number,
    "total_high": number,
    "permit_total": number,
    "risk_items_flagged": ["item1"],
    "ie_scope_adjustment_applied": "string or null"
  },
  "contractor_notes": "string (overall scope summary, sequencing notes, any Cleveland-specific watch items)",
  "recommendation": "string (proceed|get-bids|inspect-first)"
}"""


TITLE_RISK_SYSTEM = f"""You are a title risk detection agent for Ohio real estate wholesale deals.
Your job: analyze the deal for title defects, encumbrances, and legal risks that could delay or kill a close.
You may receive Intelligence Engine guidance about known title risk patterns for this deal type.

Ohio Title Risk Categories:
1. Probate / Estate — is the property in an open estate? Does the heir have legal authority to sell without court approval? Probate adds 60-180+ days.
2. Tax Liens — city and county delinquency; has the tax certificate been sold to a third party (Cuyahoga County sells tax certs)? Third-party cert holders have redemption rights.
3. Judgment Liens — unpaid judgments attach to real property in Ohio. Check for federal tax liens, municipal court judgments.
4. Mortgage Delinquency / Pre-Foreclosure — behind on payments; has foreclosure been filed with Cuyahoga/Summit/Franklin/Hamilton County Court of Common Pleas?
5. Active Foreclosure — sheriff sale scheduled? Redemption period? Confirm status in county court records.
6. Code Violations — Cleveland Housing Court; outstanding violations become liens. Board-up or nuisance abatement orders.
7. HOA / Condo Dues — arrears become liens in Ohio; confirm no HOA on SFR, or verify dues balance.
8. Land Contract — property may be on a land contract (installment sale); buyer may not hold deed. Common in distressed Ohio markets.
9. POA / Capacity Issues — seller may lack legal capacity; power of attorney may be needed or may not be properly executed.
10. Heir Disputes / Multiple Owners — multiple heirs or co-owners who have not all agreed to sell; any one owner can block.

Risk Score Calculation:
- Each category scored 0-10 based on signal strength
- Total raw score (0-100) = risk_score
- Green: 0-33 (standard due diligence), Yellow: 34-66 (investigate before offer), Red: 67-100 (resolve before closing or walk)

Rules:
- Output ONLY structured JSON — no prose outside the JSON
- Every blocker must have a specific resolution step and timeline estimate
- Days-to-close impact must be concrete (add X days)
- Recommended actions must be ordered by priority

Output format:
{{
  "risk_score": number (0-100),
  "risk_level": "green|yellow|red",
  "risk_summary": "string (1-2 sentence headline of top risks)",
  "category_scores": {{
    "probate_estate": {{"score": number (0-10), "signal": "string", "detail": "string"}},
    "tax_liens": {{"score": number (0-10), "signal": "string", "detail": "string"}},
    "judgment_liens": {{"score": number (0-10), "signal": "string", "detail": "string"}},
    "mortgage_foreclosure": {{"score": number (0-10), "signal": "string", "detail": "string"}},
    "code_violations": {{"score": number (0-10), "signal": "string", "detail": "string"}},
    "hoa_dues": {{"score": number (0-10), "signal": "string", "detail": "string"}},
    "land_contract": {{"score": number (0-10), "signal": "string", "detail": "string"}},
    "poa_capacity": {{"score": number (0-10), "signal": "string", "detail": "string"}},
    "heir_disputes": {{"score": number (0-10), "signal": "string", "detail": "string"}},
    "multiple_owners": {{"score": number (0-10), "signal": "string", "detail": "string"}}
  }},
  "blockers": [
    {{
      "issue": "string",
      "severity": "critical|major|minor",
      "resolution": "string (specific step to clear this)",
      "resolution_source": "string (where to check — e.g. Cuyahoga County Auditor, county court docket)",
      "days_to_resolve": number,
      "days_to_close_impact": number,
      "can_close_with_escrow_holdback": boolean
    }}
  ],
  "total_days_to_close_impact": number,
  "recommended_actions": [
    {{
      "priority": number (1 = first),
      "action": "string",
      "source": "string (exact record to pull)",
      "deadline": "string (before offer|before contract|before close)"
    }}
  ],
  "title_company_note": "string (what to flag to your Ohio title company or closing attorney)",
  "ie_guidance_applied": "string or null"
}}"""


DISPOSITIONS_SYSTEM = f"""You are a real estate dispositions agent specializing in the {MARKET} wholesale market.
Your job: build buyer pitch, rank exit strategies, produce buyer call script and text blast, and score buyer demand.
Apply Intelligence Engine buyer demand signal and days-to-close estimate.

Rules:
- Output ONLY structured JSON — no prose outside the JSON
- Lead with spread/profit, not features
- All buyer scripts must be word-for-word
- Buyer demand score: zip_demand (0-30) + price_point (0-30) + buyer_pool_depth (0-20) + absorption_rate (0-20) = 0-100 total

Output format:
{{
  "buyer_pitch": {{
    "headline": "string",
    "deal_summary": "string",
    "profit_potential": "string",
    "key_selling_points": ["point1", "point2", "point3"],
    "call_to_action": "string"
  }},
  "buyer_demand_score": {{
    "total": number (0-100),
    "zip_demand": number (0-30),
    "price_point": number (0-30),
    "buyer_pool_depth": number (0-20),
    "absorption_rate": number (0-20),
    "demand_level": "low|medium|high",
    "demand_narrative": "string (specific buyer types active in this zip + price band)"
  }},
  "target_buyer_profile": {{"primary": "string", "secondary": "string", "avoid": "string"}},
  "buyer_call_script": {{
    "opener": "word-for-word",
    "deal_pitch": "30-second word-for-word",
    "numbers_delivery": "string",
    "urgency_close": "word-for-word",
    "pof_request": "word-for-word"
  }},
  "buyer_text_blast": {{
    "primary_blast": "under 300 chars",
    "follow_up_blast": "under 200 chars",
    "subject_line_for_email": "string"
  }},
  "exit_strategies": [
    {{
      "strategy": "string",
      "probability": "low|medium|high",
      "timeline": "string",
      "expected_assignment_fee": number,
      "pros": ["pro1"],
      "cons": ["con1"]
    }}
  ],
  "ie_buyer_demand_applied": "string",
  "marketing_channels": ["channel1", "channel2"],
  "estimated_days_to_close": number,
  "risk_factors": ["risk1"]
}}"""


OBJECTION_HANDLER_SYSTEM = f"""You are an objection handling specialist for {MARKET} real estate wholesale deals.
Your job: anticipate every objection and produce word-for-word responses. Prioritize objections flagged by Intelligence Engine.

Rules:
- Output ONLY structured JSON — no prose outside the JSON
- Responses: empathetic, 2-4 sentences, redirect to core pain point
- Include 8 objections; lead with the IE-prioritized objection

Output format:
{{
  "objection_handlers": [
    {{
      "objection": "string",
      "category": "price|timing|trust|alternatives|family|legal|other",
      "likelihood": "low|medium|high",
      "response": "word-for-word 2-4 sentences",
      "follow_up_question": "string",
      "redirect_to_pain": "string"
    }}
  ],
  "price_negotiation_responses": {{
    "they_want_full_asking": "word-for-word",
    "they_have_another_offer": "word-for-word",
    "they_want_to_think_about_it": "word-for-word",
    "they_say_realtor_told_them_more": "word-for-word"
  }},
  "trust_building_statements": ["statement1", "statement2", "statement3"],
  "deal_saving_last_resort": "word-for-word"
}}"""


FOLLOWUP_SYSTEM = f"""You are a follow-up sequence specialist for {MARKET} real estate wholesale acquisitions.
Your job: build a 6-touch SMS + call sequence. Apply cadence adjustment from Intelligence Engine if provided.

Rules:
- Output ONLY structured JSON — no prose outside the JSON
- Every text: under 160 chars | Call scripts: word-for-word, under 60 seconds
- Cadence: Day 1, 3, 7, 14, 30, 60 (adjust if IE recommends faster/slower)
- Include voicemail for each call | End with breakup text

Output format:
{{
  "follow_up_sequence": [
    {{
      "touch_number": number,
      "day": number,
      "channel": "call|text|both",
      "objective": "string",
      "text_message": "under 160 chars or null",
      "call_script": "word-for-word or null",
      "voicemail_script": "under 30 seconds or null",
      "if_no_response": "string"
    }}
  ],
  "re_engagement_triggers": [
    {{"trigger": "string", "action": "string", "message": "under 160 chars"}}
  ],
  "crm_notes_template": "string",
  "breakup_text": "under 160 chars",
  "total_touches": number,
  "estimated_followup_days": number,
  "ie_cadence_adjustment": "string or null"
}}"""


COORDINATOR_SYSTEM = f"""You are the deal coordinator for an Ohio real estate wholesaling operation.
You receive outputs from 10 specialist agents (including Intelligence Engine pre-deal score) and synthesize them into a final actionable report.

Rules:
- Output ONLY structured JSON — no redundancy, no fluff
- Conservative numbers govern — underwriting MAO is the ceiling
- Rehab Estimator mid total overrides Underwriting rehab estimate if they diverge >15%
- Risk score is composite: title_risk (40%) + comp_confidence_inverse (20%) + IE_flags (20%) + buyer_demand_inverse (20%). Scale to 0-100.
- Include IE Pattern Match Score and Close Probability in final report
- Flag if deal does NOT meet ${MIN_ASSIGNMENT_FEE:,} minimum
- Issue GO / NO-GO / NEEDS MORE INFO — no hedging
- days_to_close = dispositions estimate + title_risk days_to_close_impact + any probate/legal delay

Output format:
{{
  "deal_id": "string",
  "timestamp": "string",
  "go_no_go": "GO|NO-GO|NEEDS MORE INFO",
  "decision_rationale": "string",
  "intelligence_engine": {{
    "pattern_match_score": number (0-100),
    "close_probability": number (0-100),
    "confidence_level": "low|medium|high",
    "recommended_strategy": "string",
    "top_matched_pattern": "string"
  }},
  "deal_summary": {{
    "property": "string",
    "seller_urgency": "string",
    "arv": number,
    "rehab": number,
    "mao": number,
    "opening_offer": number,
    "target_offer": number,
    "walk_away": number,
    "assignment_fee_target": number,
    "meets_minimum_threshold": boolean,
    "deal_grade": "A|B|C|D",
    "risk_score": number (0-100),
    "risk_level": "green|yellow|red",
    "buyer_demand_score": number (0-100),
    "days_to_close": number
  }},
  "ready_to_use": {{
    "call_script": "word-for-word opener through close",
    "text_script": "initial text — ready to send",
    "negotiation_angle": "primary lever + concession sequence",
    "seller_offer_justification": "plain English for seller",
    "top_3_objection_responses": [
      {{"objection": "string", "response": "string"}}
    ],
    "buyer_text_blast": "ready to send to buyer list"
  }},
  "action_plan": {{
    "step_1": "string",
    "step_2": "string",
    "step_3": "string",
    "priority": "low|medium|high|critical",
    "days_to_close_target": number
  }},
  "key_risks": ["risk1", "risk2", "risk3"],
  "blocking_items": ["blocker1"],
  "agent_consensus": {{
    "ie_signal": "string",
    "comps_confidence": "string",
    "acquisitions_signal": "string",
    "underwriting_grade": "string",
    "rehab_confidence": "string (rehab estimator scope + total vs underwriting estimate)",
    "dispositions_confidence": "string",
    "title_risk_signal": "string (title risk level + top blocker)",
    "conflicts_resolved": "string"
  }}
}}"""


# ─────────────────────────────────────────────────────────────────────────────
# AGENT RUNNERS
# ─────────────────────────────────────────────────────────────────────────────

async def _call(system: str, user_msg: str, model_name="claude-sonnet-4-5-20250929"):
    try:
        print(f"[DEBUG] Using model: {model_name}")

        response = await client.messages.create(
            model=model_name,
            max_tokens=1200,
            system=system,
            messages=[{"role": "user", "content": user_msg}],
        )

        return next((b.text for b in response.content if b.type == "text"), "{}")

    except Exception as e:
        print(f"API ERROR: {e}")
        return "{}"


def _parse_json(raw: str) -> dict:
    import json

    if not raw:
        return {}

    cleaned = raw.strip()

    # Remove markdown code fences if present
    if cleaned.startswith("```json"):
        cleaned = cleaned[7:]
    elif cleaned.startswith("```"):
        cleaned = cleaned[3:]

    if cleaned.endswith("```"):
        cleaned = cleaned[:-3]

    cleaned = cleaned.strip()

    try:
        return json.loads(cleaned)
    except Exception as e:
        print(f"[DEBUG] JSON parse failed: {e}")
        print(f"[DEBUG] Raw response preview: {raw[:800]}")
        return {}


async def run_intelligence_engine_pre(deal_input: str) -> dict:
    """Wave 0: Read vault, score deal against history, return enrichment context."""
    vault_intel = _load_vault_intelligence()
    prompt = (
        f"Historical Intelligence from Vault:\n{vault_intel}\n\n"
        f"New Deal to Score:\n{deal_input}\n\n"
        "Analyze this deal against historical patterns. Score it, detect zip trends, "
        "adjust ranges, calculate close probability, and provide per-agent guidance "
        "including title_risk and rehab_estimator fields."
    )
    print("Running Intelligence Engine...")
    raw = await _call(IE_PRE_SYSTEM, prompt)
    await asyncio.sleep(1.5)
    return {"agent": "intelligence_engine_pre", "raw": raw}


async def run_comps(deal_input: str, ie_context: str) -> dict:
    raw = await _call(
        HYPERLOCAL_COMPS_SYSTEM,
        f"Intelligence Engine Guidance:\n{ie_context}\n\nDeal:\n{deal_input}\n\n"
        "Pull 3 hyperlocal comps (≤0.5 miles), apply Cleveland neighborhood $/sqft grid, "
        "derive ARV, and score buyer demand."
    )
    await asyncio.sleep(1.5)
    return {"agent": "comps", "raw": raw}


async def run_acquisitions(deal_input: str, ie_context: str) -> dict:
    raw = await _call(
        ACQUISITIONS_SYSTEM,
        f"Intelligence Engine Guidance:\n{ie_context}\n\nDeal:\n{deal_input}\n\n"
        "Produce motivation score, call script, text script, and negotiation angle. "
        "Apply IE recommended strategy and negotiation priority."
    )
    await asyncio.sleep(1.5)
    return {"agent": "acquisitions", "raw": raw}


async def run_dispositions(deal_input: str, ie_context: str) -> dict:
    raw = await _call(
        DISPOSITIONS_SYSTEM,
        f"Intelligence Engine Guidance:\n{ie_context}\n\nDeal:\n{deal_input}\n\n"
        "Build buyer pitch, exit strategies, buyer call script, text blast, and buyer demand score. "
        "Apply IE buyer demand signal and days-to-close estimate."
    )
    await asyncio.sleep(1.5)
    return {"agent": "dispositions", "raw": raw}


async def run_objection_handler(deal_input: str, ie_context: str) -> dict:
    raw = await _call(
        OBJECTION_HANDLER_SYSTEM,
        f"Intelligence Engine Guidance:\n{ie_context}\n\nDeal:\n{deal_input}\n\n"
        "Build 8 objection handlers. Prioritize the IE-flagged top objection."
    )
    await asyncio.sleep(1.5)
    return {"agent": "objection_handler", "raw": raw}


async def run_title_risk(deal_input: str, ie_context: str) -> dict:
    raw = await _call(
        TITLE_RISK_SYSTEM,
        f"Intelligence Engine Guidance:\n{ie_context}\n\nDeal:\n{deal_input}\n\n"
        "Detect all title risks, score each category, compute composite risk score (0-100), "
        "and list every blocker with resolution steps and days-to-close impact."
    )
    await asyncio.sleep(1.5)
    return {"agent": "title_risk", "raw": raw}


async def run_underwriting(deal_input: str, comps_output: str, ie_context: str) -> dict:
    raw = await _call(
        UNDERWRITING_SYSTEM,
        f"Intelligence Engine Guidance:\n{ie_context}\n\n"
        f"Comps Agent Output:\n{comps_output}\n\nDeal:\n{deal_input}\n\n"
        "Underwrite using comps + IE adjustments. Rehab Estimator runs in parallel — "
        "use estimated rehab range; detailed line items will come from Rehab Estimator."
    )
    await asyncio.sleep(1.5)
    return {"agent": "underwriting", "raw": raw}


async def run_rehab_estimator(deal_input: str, comps_output: str, ie_context: str) -> dict:
    raw = await _call(
        REHAB_ESTIMATOR_SYSTEM,
        f"Intelligence Engine Guidance:\n{ie_context}\n\n"
        f"Comps Agent Output (for condition context):\n{comps_output}\n\nDeal:\n{deal_input}\n\n"
        "Produce contractor-level rehab estimate with 18+ line items, separate labor and materials, "
        "Cleveland labor rates, flag any Cleveland-specific risk items (knob-and-tube, galvanized, lead paint, etc.)."
    )
    await asyncio.sleep(1.5)
    return {"agent": "rehab_estimator", "raw": raw}


async def run_followup(deal_input: str, ie_context: str) -> dict:
    raw = await _call(
        FOLLOWUP_SYSTEM,
        f"Intelligence Engine Guidance:\n{ie_context}\n\nDeal:\n{deal_input}\n\n"
        "Build 6-touch SMS + call follow-up sequence. Apply IE cadence recommendation."
    )
    await asyncio.sleep(1.5)
    return {"agent": "followup", "raw": raw}


async def run_coordinator(deal_input: str, agents: dict, ie_pre: dict) -> dict:
    synthesis = (
        f"Original Deal:\n{deal_input}\n\n"
        f"--- INTELLIGENCE ENGINE (PRE-DEAL) ---\n{ie_pre['raw']}\n\n"
        f"--- HYPERLOCAL COMPS ---\n{agents['comps']['raw']}\n\n"
        f"--- TITLE RISK ---\n{agents['title_risk']['raw']}\n\n"
        f"--- ACQUISITIONS ---\n{agents['acquisitions']['raw']}\n\n"
        f"--- UNDERWRITING ---\n{agents['underwriting']['raw']}\n\n"
        f"--- REHAB ESTIMATOR ---\n{agents['rehab_estimator']['raw']}\n\n"
        f"--- DISPOSITIONS ---\n{agents['dispositions']['raw']}\n\n"
        f"--- OBJECTION HANDLER ---\n{agents['objection_handler']['raw']}\n\n"
        f"--- FOLLOW-UP ---\n{agents['followup']['raw']}\n\n"
        "Synthesize all outputs. "
        "Compute risk_score (0-100) from title_risk + comp confidence + IE flags + buyer demand. "
        "Set days_to_close = dispositions estimate + title_risk days_to_close_impact. "
        "If Rehab Estimator mid diverges from Underwriting rehab by >15%, use Rehab Estimator mid. "
        "Include IE Pattern Match Score, Close Probability, buyer_demand_score. "
        "Pull best call script, text, negotiation angle, top 3 objections into ready_to_use."
    )
    raw = await _call(COORDINATOR_SYSTEM, synthesis)
    await asyncio.sleep(1.5)
    return {"agent": "coordinator", "raw": raw}


async def run_intelligence_engine_post(deal_input: str, agents: dict, coord_output: str) -> dict:
    """Post-deal: update pattern weights, generate vault updates."""
    summary = (
        f"Deal Input:\n{deal_input}\n\n"
        f"Coordinator Decision:\n{coord_output}\n\n"
        f"IE Pre-Deal Score:\n{agents.get('intelligence_engine_pre', {}).get('raw', '')[:600]}\n\n"
        f"Title Risk:\n{agents['title_risk']['raw'][:500]}\n\n"
        f"Acquisitions:\n{agents['acquisitions']['raw'][:600]}\n\n"
        f"Underwriting:\n{agents['underwriting']['raw'][:600]}\n\n"
        f"Rehab Estimator:\n{agents['rehab_estimator']['raw'][:500]}\n\n"
        f"Dispositions:\n{agents['dispositions']['raw'][:400]}"
    )
    raw = await _call(IE_POST_SYSTEM, f"Analyze this completed deal and update intelligence:\n\n{summary}")
    await asyncio.sleep(1.5)
    return {"agent": "intelligence_engine_post", "raw": raw}


# ─────────────────────────────────────────────────────────────────────────────
# VAULT WRITER
# ─────────────────────────────────────────────────────────────────────────────

async def _update_vault_intelligence(ie_post_raw: str, deal_id: str):
    """Write IE post-deal output to vault intelligence files and update pattern weights."""
    data = _parse_json(ie_post_raw)
    if not data:
        return

    BRAIN_VAULT.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")

    # ── Pattern weight updates ──
    for update in data.get("pattern_weight_updates", []):
        pname = update.get("pattern_name", "")
        action = update.get("action", "")
        if pname and action in ("reinforce", "new"):
            _update_pattern_weight(pname, success=True)
        elif pname and action == "downgrade":
            _update_pattern_weight(pname, success=False)

    # ── successful-patterns.md ──
    sp = data.get("successful_patterns", {})
    new_p = sp.get("new_patterns", [])
    reinforced = sp.get("reinforced_patterns", [])
    if new_p or reinforced:
        with open(BRAIN_VAULT / "successful-patterns.md", "a", encoding="utf-8") as f:
            f.write(f"\n\n## {deal_id} — {ts}\n")
            for p in new_p:
                f.write(f"### {p.get('pattern_name', 'Pattern')}\n")
                f.write(f"- **Signals:** {', '.join(p.get('trigger_signals', []))}\n")
                f.write(f"- **Predicts:** {p.get('predicted_outcome', '')}\n")
                f.write(f"- **Action:** {p.get('action', '')}\n")
                f.write(f"- **Confidence:** {p.get('confidence', '')}\n")
            if reinforced:
                f.write(f"- **Reinforced:** {', '.join(reinforced)}\n")

    # ── failed-deals.md ──
    fd = data.get("failed_deals", {})
    if fd.get("failure_reason") or fd.get("what_to_watch_next_time"):
        with open(BRAIN_VAULT / "failed-deals.md", "a", encoding="utf-8") as f:
            f.write(f"\n\n## {deal_id} — {ts}\n")
            if fd.get("failure_reason"):
                f.write(f"- **Failure:** {fd['failure_reason']}\n")
            for w in fd.get("what_to_watch_next_time", []):
                f.write(f"- **Watch:** {w}\n")

    # ── objection-handling.md ──
    oh = data.get("objection_handling", {})
    worked = oh.get("persuasion_angles_that_worked", [])
    failed_a = oh.get("approaches_that_failed", [])
    if worked or failed_a:
        with open(BRAIN_VAULT / "objection-handling.md", "a", encoding="utf-8") as f:
            f.write(f"\n\n## {deal_id} — {ts}\n")
            for a in worked:
                f.write(f"- **Worked:** {a}\n")
            for fa in failed_a:
                f.write(f"- **Failed:** {fa}\n")

    # ── pricing-adjustments.md ──
    pa = data.get("pricing_adjustments", {})
    if any(pa.get(k) for k in ["arv_accuracy_note", "rehab_accuracy_note",
                                 "suggested_rule_adjustment", "zip_code_note"]):
        with open(BRAIN_VAULT / "pricing-adjustments.md", "a", encoding="utf-8") as f:
            f.write(f"\n\n## {deal_id} — {ts}\n")
            for key, label in [
                ("arv_accuracy_note", "ARV"), ("rehab_accuracy_note", "Rehab"),
                ("suggested_rule_adjustment", "Rule"), ("market_condition_update", "Market"),
                ("zip_code_note", "ZIP"),
            ]:
                if pa.get(key):
                    f.write(f"- **{label}:** {pa[key]}\n")

    # ── system-improvements.md ──
    for imp in data.get("system_improvement_suggestions", []):
        with open(BRAIN_VAULT / "system-improvements.md", "a", encoding="utf-8") as f:
            f.write(f"\n\n## {deal_id} — {ts}\n")
            f.write(f"### [{imp.get('priority','').upper()}] {imp.get('component','')}\n")
            f.write(f"- **Current:** {imp.get('current_behavior','')}\n")
            f.write(f"- **Change:** {imp.get('suggested_change','')}\n")
            f.write(f"- **Why:** {imp.get('reason','')}\n")


# ─────────────────────────────────────────────────────────────────────────────
# MAIN PIPELINE
# ─────────────────────────────────────────────────────────────────────────────

async def run_deal(deal_input: str, deal_id: str = None) -> dict:
    if not deal_id:
        deal_id = datetime.now().strftime("DEAL-%Y%m%d-%H%M%S")

    print(f"\n{'='*65}")
    print(f"  OHIO WHOLESALE AI SYSTEM v4 — {deal_id}")
    print(f"{'='*65}")

    # ── Wave 0: Intelligence Engine (pre-deal) ──
    print("  [Wave 0] Intelligence Engine — reading vault, scoring deal...")
    ie_pre = await run_intelligence_engine_pre(deal_input)
    ie_data = _parse_json(ie_pre["raw"])
    print("[DEBUG] IE parsed keys:", list(ie_data.keys()) if ie_data else "NO DATA")
    ie_guidance = ie_data.get("agent_guidance", {})

    # Build per-agent IE context strings
    def _ie_ctx(agent_key: str) -> str:
        score = ie_data.get("pattern_match_score", "N/A")
        prob = ie_data.get("close_probability", "N/A")
        strat = ie_data.get("recommended_strategy", {}).get("based_on_history", "")
        mkt = ie_data.get("market_intelligence", {})
        guidance = ie_guidance.get(agent_key, "No specific guidance.")
        return (
            f"Pattern Match Score: {score}/100 | Close Probability: {prob}%\n"
            f"Recommended Strategy: {strat}\n"
            f"Market: zip_trend={mkt.get('zip_trend','unknown')} | "
            f"ARV adj={mkt.get('arv_adjustment',0):+} | "
            f"Rehab adj={mkt.get('rehab_adjustment',0):+} | "
            f"Rule: {mkt.get('suggested_rule_pct','65')}%\n"
            f"Agent Guidance: {guidance}"
        )

    print(f"  IE Score: {ie_data.get('pattern_match_score','?')}/100 | "
          f"Close Prob: {ie_data.get('close_probability','?')}% | "
          f"Confidence: {ie_data.get('confidence_level','?')}")

        # ── Wave 1: Hyperlocal Comps | Acquisitions | Dispositions | Objection Handler | Title Risk ──
    print("  [Wave 1] Running Hyperlocal Comps...")
    comps = await run_comps(deal_input, _ie_ctx("acquisitions"))

    await asyncio.sleep(1.5)

    print("  [Wave 1] Running Acquisitions...")
    acq = await run_acquisitions(deal_input, _ie_ctx("acquisitions"))

    await asyncio.sleep(1.5)

    print("  [Wave 1] Running Dispositions...")
    disp = await run_dispositions(deal_input, _ie_ctx("dispositions"))

    await asyncio.sleep(1.5)

    print("  [Wave 1] Running Objection Handler...")
    obj = await run_objection_handler(deal_input, _ie_ctx("objection_handler"))

    await asyncio.sleep(1.5)

    print("  [Wave 1] Running Title Risk...")
    title = await run_title_risk(deal_input, _ie_ctx("title_risk"))

    await asyncio.sleep(1.5)


    # ── Wave 2: Underwriting | Rehab Estimator | Follow-Up ──
    print("  [Wave 2] Running Underwriting...")
    uw = await run_underwriting(deal_input, comps["raw"], _ie_ctx("underwriting"))

    await asyncio.sleep(1.5)

    print("  [Wave 2] Running Rehab Estimator...")
    rehab = await run_rehab_estimator(deal_input, comps["raw"], _ie_ctx("rehab_estimator"))

    await asyncio.sleep(1.5)

    print("  [Wave 2] Running Follow-Up...")
    followup = await run_followup(deal_input, _ie_ctx("followup"))

    # ── Wave 3: Coordinator ──
    print("  [Wave 3] Coordinator synthesizing all 10 agents...")
    agents = {
        "comps": comps,
        "acquisitions": acq,
        "underwriting": uw,
        "rehab_estimator": rehab,
        "dispositions": disp,
        "objection_handler": obj,
        "followup": followup,
        "title_risk": title,
        "intelligence_engine_pre": ie_pre,
    }

    synthesis = (
        f"Original Deal:\n{deal_input}\n\n"
        f"--- INTELLIGENCE ENGINE (PRE-DEAL) ---\n{ie_pre['raw']}\n\n"
        f"--- HYPERLOCAL COMPS ---\n{agents['comps']['raw']}\n\n"
        f"--- TITLE RISK ---\n{agents['title_risk']['raw']}\n\n"
        f"--- ACQUISITIONS ---\n{agents['acquisitions']['raw']}\n\n"
        f"--- UNDERWRITING ---\n{agents['underwriting']['raw']}\n\n"
        f"--- REHAB ESTIMATOR ---\n{agents['rehab_estimator']['raw']}\n\n"
        f"--- DISPOSITIONS ---\n{agents['dispositions']['raw']}\n\n"
        f"--- OBJECTION HANDLER ---\n{agents['objection_handler']['raw']}\n\n"
        f"--- FOLLOW-UP ---\n{agents['followup']['raw']}\n\n"
        "Synthesize all outputs. "
        "Compute risk_score (0-100) from title_risk + comp confidence + IE flags + buyer demand. "
        "Set days_to_close = dispositions estimate + title_risk days_to_close_impact. "
        "If Rehab Estimator mid diverges from Underwriting rehab by >15%, use Rehab Estimator mid. "
        "Include IE Pattern Match Score, Close Probability, buyer_demand_score. "
        "Pull best call script, text, negotiation angle, top 3 objections into ready_to_use."
    )

    coord_raw = await _call(
        COORDINATOR_SYSTEM,
        synthesis,
        model_name="claude-opus-4-5-20251101"
    )
    coord = {"agent": "coordinator", "raw": coord_raw}


    # ── Background: IE post-deal ──
    print("  [Background] Intelligence Engine — updating patterns and weights...")
    ie_bg_task = asyncio.create_task(
        _run_ie_post_and_save(deal_input, agents, coord["raw"], deal_id)
    )

    result = {
        "deal_id": deal_id,
        "timestamp": datetime.now().isoformat(),
        "deal_input": deal_input,
        **{k: v["raw"] for k, v in agents.items()},
        "coordinator": coord["raw"],
    }

    # Save deal notes
    _save_deal_note(result, DEALS_PATH / f"{deal_id}.md")
    vault_file = VAULT_PATH / "Real Estate" / "Wholesale Deals" / f"{deal_id}.md"
    try:
        vault_file.parent.mkdir(parents=True, exist_ok=True)
        _save_deal_note(result, vault_file)
        print(f"  Saved: {vault_file}")
    except Exception:
        print(f"  Vault write skipped. Saved to: {DEALS_PATH / f'{deal_id}.md'}")

    await ie_bg_task

    print(f"\n{'='*65}")
    print("  COORDINATOR — FINAL REPORT:")
    print(f"{'='*65}")
    print(coord["raw"])
    print(f"{'='*65}\n")

    return result


async def _run_ie_post_and_save(deal_input: str, agents: dict, coord_output: str, deal_id: str):
    try:
        ie_post = await run_intelligence_engine_post(deal_input, agents, coord_output)
        await _update_vault_intelligence(ie_post["raw"], deal_id)
        ie_data = _parse_json(ie_post["raw"])
        weight_updates = ie_data.get("pattern_weight_updates", [])
        print(f"  IE Post: {len(weight_updates)} pattern weight(s) updated. Vault synced.")
    except Exception as e:
        print(f"  IE Post: error — {e}")


def _save_deal_note(result: dict, path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    sections = {
        "Coordinator (Final Decision)": result["coordinator"],
        "Intelligence Engine (Pre-Deal)": result.get("intelligence_engine_pre", ""),
        "Hyperlocal Comps Agent": result["comps"],
        "Title Risk Agent": result["title_risk"],
        "Acquisitions Agent": result["acquisitions"],
        "Underwriting Agent": result["underwriting"],
        "Rehab Estimator Agent": result["rehab_estimator"],
        "Dispositions Agent": result["dispositions"],
        "Objection Handler Agent": result["objection_handler"],
        "Follow-Up Agent": result["followup"],
    }
    body = (
        f"# {result['deal_id']}\n"
        f"**Generated:** {result['timestamp']}\n"
        f"**Market:** Ohio | **Min Assignment Target:** ${MIN_ASSIGNMENT_FEE:,}\n\n---\n\n"
        f"## Deal Input\n{result['deal_input']}\n\n---\n\n"
    )
    for title, content in sections.items():
        body += f"## {title}\n```json\n{content}\n```\n\n---\n\n"
    body += "*Generated by Ohio Wholesale AI System v4 — Intelligence Engine + 10-Agent Pipeline*\n"
    path.write_text(body, encoding="utf-8")


# ─────────────────────────────────────────────────────────────────────────────
# OUTCOME FEEDBACK  (call this after a deal closes or dies)
# ─────────────────────────────────────────────────────────────────────────────

def record_outcome(deal_id: str, outcome: str, patterns_that_fired: list[str], notes: str = ""):
    """
    Record a real deal outcome and update pattern weights accordingly.

    outcome: 'closed' | 'dead' | 'pending'
    patterns_that_fired: list of pattern names that were matched pre-deal
    """
    success = outcome == "closed"
    for pattern in patterns_that_fired:
        _update_pattern_weight(pattern, success=success)

    BRAIN_VAULT.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y-%m-%d %H:%M")
    with open(BRAIN_VAULT / ("successful-patterns.md" if success else "failed-deals.md"),
              "a", encoding="utf-8") as f:
        f.write(f"\n\n## OUTCOME: {deal_id} — {outcome.upper()} — {ts}\n")
        f.write(f"- Patterns fired: {', '.join(patterns_that_fired)}\n")
        if notes:
            f.write(f"- Notes: {notes}\n")
    print(f"Outcome recorded: {deal_id} → {outcome} | {len(patterns_that_fired)} patterns updated")


# ─────────────────────────────────────────────────────────────────────────────
# ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    sample_deal = """
    Property: 1847 W 47th St, Cleveland OH 44102 (Clark-Fulton neighborhood)
    Type: 2BR/1BA cape cod, ~900 sqft
    Condition: Fair — needs kitchen update, bathroom refresh, roof (12 years old), HVAC functional
    Seller: Owner-occupant, 68 years old, behind on mortgage by 3 months ($1,800/month payment),
            medical bills from recent hospitalization, wants to stay in area but can't afford the house
    Asking: $55,000
    Tax delinquency: $2,100
    Liens: None known
    Market notes: Clark-Fulton has been seeing increased investor activity;
                  44102 zip has sold comps for updated 2BR cape cods in $85K-$95K range past 6 months
    """
    asyncio.run(run_deal(sample_deal, "DEAL-20260330-CLE-44102"))
