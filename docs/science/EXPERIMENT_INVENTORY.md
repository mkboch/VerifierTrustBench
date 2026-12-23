# Complete experiment inventory

Every experiment run in this programme, with its status. Superseded and
confounded work is listed, not hidden: it is part of how the corrected result
was reached.

| Key | Title | Status | Classification |
|---|---|---|---|
| `experiment_A` | Experiment A, five systems | **EXPLORATORY_AND_CONFOUNDED** | exploratory |
| `experiment_E1` | Experiment E1, previously unused relations | **REPLICATION** | established |
| `experiment_F` | Corrected Experiment F | **PRIMARY** | established |
| `fixed_configuration_repeatability` | Fixed-configuration execution repeatability | **ESTABLISHED_NARROW** | established |
| `frontier_ai_evaluation` | Frontier API AI judge evaluation | **COMPLETE** | established |
| `grounded_endpoint` | Deterministic lexical and checker-grounded scoring | **POST_HOC** | exploratory |
| `local_ai_evaluation` | Local open-weight AI judge evaluation | **COMPLETE** | established |
| `original_disclosure` | Original disclosure and response-format experiments | **SUPERSEDED** | exploratory |

## How to read the statuses

| Status | Meaning |
|---|---|
| `PRIMARY` | the confirmatory result for its question |
| `REPLICATION` | repeats a primary result on previously unused relations |
| `COMPLETE` | ran to completion; see its own limitations |
| `ESTABLISHED_NARROW` | established, but over a deliberately narrow scope |
| `EXPLORATORY_AND_CONFOUNDED` | computed, but a confound prevents causal reading |
| `POST_HOC` | the endpoint was defined after outcomes were known |
| `SUPERSEDED` | replaced by a later, corrected experiment |

## The two that are most often misread

**Experiment A** reports an arm contrast whose interval excludes zero. It is
**confounded**: the two arms did not receive byte-identical payloads, so the
contrast mixes response format with payload differences. It does not isolate
response format. Experiment F corrects exactly this.

**Experiment E1** is a **replication on previously unused relations from the same
manuscript corpus**. It is not evidence of generalization to unseen manuscripts,
authors, venues or fields.

