# Proposal (submitted before implementation)

**Election Desk AI Assistant - 2024 Sri Lankan Presidential Election (AWS).**
The target users are the results desk of a television newsroom (producers, data analysts and the
on-air anchor) on election night. Their workflow is to receive each of the 182 official results
(160 polling divisions and 22 district postal results) as the Election Commission releases them,
put a "Key Race Alert" on screen, update the national and district tallies, and give the anchor a
short, accurate script within seconds. A **custom ML model** (scikit-learn, trained and registered
with Amazon SageMaker, served from a serverless endpoint behind an API-key-protected API Gateway)
classifies every new result as a *High-Margin Stronghold* or a *Tight Contest / Swing Division*
from turnout, postal-vote ratio, top-two margin, minor-candidate share and rejected-vote rate, so
producers know which races deserve airtime. A **managed foundation model** (Anthropic Claude on
Amazon Bedrock with Bedrock Guardrails) turns the official numbers, the ML label and a field
observer's note into a validated JSON "Live Anchor Briefing". Data: the polling-division
structure of the 2024 election with synthetic vote counts calibrated to approximate public
district-level patterns (an official results CSV can be ingested instead), and fabricated observer
notes containing fake Sri Lankan NIC numbers, phone numbers and e-mails for PII testing; no real
personal data is used. Cloud platform: AWS. **Failure scenario:** if Bedrock times out or is
throttled at the peak of the night, or returns an unsafe or ungrounded script (for example a
claim that a result is "rigged" or a wrong vote share), the anchor could broadcast misinformation
or the desk could stall; the design therefore blocks unsafe output, validates every number against
the data, and falls back to a deterministic data-only summary so the broadcast continues.
