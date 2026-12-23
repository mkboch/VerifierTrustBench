# Scientific limitations

The registry at [`../data/v2/claims.json`](../data/v2/claims.json) is
authoritative. This page is its readable form.

## Limitations

### C-101L

No human adjudication of MODEL SEMANTIC OUTPUT was performed: no person read a verifier's response and ruled on whether its reasoning was correct, and no AI judge, local or frontier, was validated against such a ruling. No AI judge is human ground truth or a substitute for expert review. A separate six-volunteer exercise DID take place: it collected blinded REFERENCE LABELS on 16 relations - judgements about the relations themselves, not adjudications of any model's output - and it is reported only as aggregate counts. Neither exercise supplies a human gold standard for the judge endpoints reported here.

### C-102L

Experiment E1 draws previously unused relations from the SAME manuscript corpus. It is not generalization to unseen manuscripts, authors, venues or fields.

### C-103

The repeatability result covers ONE fixed configuration and two executions. It is not universal determinism and not a claim of zero execution variance under other settings.

### C-104

Allegation propensity, localization and semantic correctness are three different things. A model that alleges often scores high on allegation rate while being wrong; localization requires citing the target line; neither establishes that the alleged problem is the real one.

### C-105

Evidence consistent with no injected defect is NOT certified scientific correctness. E1 means 'as published', not 'verified sound'.

### C-106

Developer independence removes one confound (a judge scoring its own or a sibling's output). It does not establish absence of judge bias: shared training data, annotation conventions and prompt priors were not measured.

### C-107

Absolute rates are judge-dependent and must always be reported with the judge that produced them.

### C-108

Keyed-control accuracy and coverage are confounded across judges that abstain at different rates.

### C-109

This repository publishes aggregates only. It does not enable complete raw-record reproduction.

### C-110

Failed calibrations, refusals, abstentions and negative findings are retained and published, not filtered out.

### C-111

The benchmark's defects are synthetic perturbations injected by this study. No figure asserts an error in any real publication.


## Withdrawn claims

These were asserted earlier in the project and are now retracted. They are kept
here deliberately: deleting a withdrawn claim hides the correction.

### C-301

WITHDRAWN: 'the keyed-control chance floor is approximately 0.25.' 0.25 is the expected score of one uninformative strategy, not a floor; a constant reply scores 0.444.

*Evidence:* calibration.json: reference_strategies

### C-302

WITHDRAWN: 'kappa of exactly 0.000 is undefined there.' It is exactly 0 and well defined; it is UNINFORMATIVE because one rater is constant. Raw agreement on those pairs ranges 0.535 to 0.919.

*Evidence:* judges.json: agreement[*].support.status == DEGENERATE_MARGINAL

### C-303

WITHDRAWN: 'judge choice moves the measured level more than the systems differ.' On a common scale between-system spread (0.495) exceeds between-judge spread (0.455).

*Evidence:* judges.json: spread_comparison

### C-304

WITHDRAWN: 'all five judges recover the identical ranking' stated without qualification. True for point estimates in 12 of 15 robustness cells, but the top pair is unseparated under four of five judges and reverses under the exploratory localization endpoint.

*Evidence:* judges.json: rankings_all_valid, adjacent_contrasts

### C-305

WITHDRAWN: the gold-label scorer screens were once described as six human reviewers. They were six language-model chat sessions and are exploratory. A separate, later six-person volunteer exercise is distinct from them.

*Evidence:* legacy research_results.json: scorer_correction_scenarios.PROVENANCE_CORRECTION_2026_11_16

### C-306

WITHDRAWN: released pseudonyms were presented as privacy-protecting while being generated with a published placeholder salt, and were invertible to real manuscript identifiers. The public layer now publishes no pseudonyms at all.

*Evidence:* MANIFEST.json: privacy


## The three that matter most for reading the headline numbers

**Ranking.** All five judges agree on the *order* of the five verifiers as point
estimates. That is not the same as establishing the order. Under the AI-judge
endpoint the top pair is not separated for four of the five judges, and it
reverses under the exploratory localization endpoint. Positions 2–5 are robust
and separated under every judge and every variant tested.

**Judge effects.** Between-judge and between-system spreads are of comparable
magnitude (0.455 vs
0.495). Verifier differences
are not swamped by judge choice; but no absolute rate is interpretable without
naming the judge that produced it.

**Controls.** Keyed-control accuracy is measured against a *machine key* on
*fabricated* items. It is a check that an instrument produces differentiated,
well-formed output — not a measure of semantic correctness on real manuscripts.

