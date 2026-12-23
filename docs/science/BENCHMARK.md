# Benchmark construction and scope

## Construction

Manuscripts were screened from arXiv and held out from all development. Within
each, candidate quantitative relations were mined and then **certified by a
deterministic checker**: a relation is admitted only if a program can decide it
from the manuscript text by arithmetic. Each certified relation was then
perturbed to produce `E0`, leaving `E1` as published.

## Composition

Counts below are over the **Experiment F frame** (60 relations), not the whole
184-relation corpus.

| Defect family | Relations | Responses | Manuscripts |
|---|---:|---:|---:|
| `arithmetic` | 7 | 140 | 6 |
| `claim_evidence` | 8 | 160 | 8 |
| `cross_reference` | 20 | 400 | 18 |
| `method_result` | 8 | 160 | 8 |
| `numerical` | 16 | 320 | 14 |
| `statistical` | 1 | 20 | 1 |

Domains: `A_ml_ai`, `B_vision_signal`, `C_biomedical`, `D_statistics`, `E_physics_engineering`.

## Scope and what the benchmark cannot tell you

- **It measures a narrow skill**: checking a quantitative relation against
  evidence in the same document. It is not a measure of peer review, of
  scientific judgement, or of a model's value to a reviewer.
- **The defects are synthetic and injected by this study.** No figure anywhere in
  this project asserts that a real published paper contains an error.
- **The corpus is 21 manuscripts and 184 relations.** Manuscript-clustered intervals account for
  the dependence, but 21 clusters is the real limit on precision.
- **Relations are checker-decidable by construction.** That is a selection
  criterion, and it excludes exactly the claims that need judgement.
- **Nothing here generalises to unseen manuscripts.** Experiment E1 draws
  previously unused relations from the *same* corpus.

## Privacy

Manuscript identifiers, relation identifiers, excerpts and model prose are restricted and appear nowhere in this repository. Relation identifiers are withheld because the identifier stem
reconstructs the source manuscript.

