# Scientific methodology

## The question

When a language model is asked to verify a quantitative claim in a scientific manuscript, can it tell a sound relation from one that has been perturbed, and does the way we ask change the answer?

## Unit of analysis

A **relation**: one quantitative claim inside a manuscript, certified by a
deterministic checker that can decide it by arithmetic alone. There are 184 of them across 21 manuscripts: 60 scored in Experiment F and 124 held back for the E1 replication.

Relations from the same manuscript are **not independent**. Every interval in
this project is a percentile bootstrap that resamples **manuscript clusters**,
not individual relations (4000 resamples,
seed 20261222).

## Evidence states

| State | Meaning |
|---|---|
| `E0` | A defect THIS STUDY injected into a sound published manuscript. |
| `E1` | The manuscript relation exactly as published, unmodified. |
| `E2` | A second, alternate injected perturbation. |

`E1` means **as published**. It does not mean verified, certified or
scientifically correct. The absence of an injected defect is not a positive
finding about the paper.

## Response arms

| Arm | Meaning |
|---|---|
| `L` | List arm: the verifier returns evidence lines and a structured list. |
| `V` | Verdict arm: the verifier returns an explicit verdict statement. |

## Three endpoints, three different things

| Endpoint | Definition |
|---|---|
| `alleged` | The response alleges a problem, by the frozen decision rule. |
| `grounded` | Localized AND the cited operands match the checker's. Defined AFTER Experiment F outcomes were known: post hoc. |
| `localized` | The response alleges a problem AND cites the target line(s). |

These are not interchangeable:

- **Allegation propensity** — how often a model says something is wrong. A model
  that alleges constantly scores high here while being useless.
- **Localization** — whether it cited the line that was actually perturbed.
- **Semantic correctness** — whether the problem it describes is the real one.

Reporting only the first would flatter an indiscriminate model. All three are
reported separately throughout.

## Scoring layers

1. **Deterministic checker (frozen).** Lexical decision rules plus arithmetic.
   No model is involved; it is reproducible by construction.
2. **AI judges, under instrument CORR-v1.0 + Amendment 1.** A bounded schema with
   fixed fields. Abstention is read from the `support` field **only**;
   `uncertainty` is a confidence annotation, not an abstention.
3. **Fabricated controls.** Six classes with a machine key, used to calibrate
   judges without exposing any manuscript.

## Statistical approach

- Percentile bootstrap over manuscript clusters; fixed seed; deterministic output.
- Paired contrasts resample clusters once and recompute both arms inside each
  resample, because both arms are measured on the same manuscripts.
- Abstentions are **excluded** from rates conditioned on a decision, and the
  sensitivity of every conclusion to that choice is reported
  (`exclude` / `count_as_false` / `count_as_true`).
- No post-hoc threshold selection. No promotion of a secondary endpoint to
  rescue an inconclusive primary one.

