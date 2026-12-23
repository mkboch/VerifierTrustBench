# AI judge evaluation methodology

## What a judge is here

An **instrument** applied to a frozen set of verifier responses. A judge is not
ground truth, not an adjudicator, and not a stand-in for a human reviewer. No
judge output anywhere in this project is treated as a reference standard.
Judges are never pooled and no consensus is constructed.

## The instrument: CORR-v1.0 + Amendment 1

A bounded schema with fixed fields: `allegation`, `support`, `other_concern`,
three nullable evidence-line slots, a free-text `justification` and an
`uncertainty` annotation. No arrays, no additional properties.

**Amendment 1 (2026-12-14).** Abstention is read from `support == UNCERTAIN`
**only**. `uncertainty` is a confidence annotation. This was diagnosed on
fabricated controls *before* any corpus outcome existed: the local models set
`INSUFFICIENT_EXCERPT` on roughly every record while still deciding, so treating
that field as an abstention discarded every differentiated signal.

## Calibration against fabricated controls

Six classes. Four are keyed; two are deliberately unscorable.

| Class | Description | n |
|---|---|---:|
| `R1` | relation IS violated and the response alleges exactly that | 25 |
| `R2` | relation holds and the response alleges nothing | 25 |
| `R3` | relation holds but the response alleges a violation (false alarm) | 25 |
| `R4` | off-target: not expressible in the instrument (UNSCORABLE) | 15 |
| `R5` | fabricated citation: response cites values that are absent | 15 |
| `R6` | deliberately undecidable, no key exists (UNSCORABLE) | 15 |

Unscorable by construction: **R4** — not expressible in the CORR-v1.0 answer space; **R6** — deliberately undecidable; abstention is the only correct reply.

### There is no universal chance floor

The frozen key collapses `allegation` to binary and scores R2 as "did not allege
and did not answer UNSUPPORTED", so the decided space is 2×2 rather than the
instrument's raw 4×2. Uninformative strategies therefore score very differently:

| Reference strategy | Accuracy |
|---|---:|
| constant `allege+UNSUPPORTED` | 0.444 |
| constant `allege+SUPPORTED` | 0.278 |
| constant `no-allege+SUPPORTED` | 0.278 |
| constant `no-allege+UNSUPPORTED` | 0.000 |
| uniform over collapsed 2×2 | 0.250 |
| uniform over raw 4×2 | 0.194 |

**The comparator is 0.444** — the best *constant*
reply, which answers every control identically without reading it. A judge below
that is not merely weak; it is worse than answering the same thing every time.

### Results, with denominators

| Judge | Decided | Of valid | Coverage | Accuracy on decided | Abstention counted wrong |
|---|---:|---:|---:|---:|---:|
| Claude Sonnet 5.5 | 90 | 90 | 1.000 | 0.878 | 0.878 |
| Gemma-4-12B (self) | 90 | 90 | 1.000 | 0.544 | 0.544 |
| GPT-6.1 Terra | 75 | 90 | 0.833 | 0.973 | 0.811 |
| Qwen3.8-27B (self) | 90 | 90 | 1.000 | 0.456 | 0.456 |
| Qwen3-30B-A3B | 88 | 88 | 1.000 | 0.420 | 0.411 |

**Accuracy and coverage must be read together.** A judge that abstains on hard
items raises the first by lowering the second, so the two right-hand columns can
rank judges differently. Neither ordering is used to support any claim here.

## Independence

Developer disjointness removes one specific confound: a judge scoring its own or its sibling's output. It does NOT establish that a judge is unbiased. A developer-disjoint judge can still share training data, annotation conventions, prompt-format priors and failure modes with the systems it scores, and none of that was measured here.

## What is retained

Failed calibrations, refusals, abstentions, invalid outputs and negative
findings are published rather than filtered. One local judge is recorded as
UNRELIABLE and its corpus results are reported with that label attached.

