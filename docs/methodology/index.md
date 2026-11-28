# Experimental methodology

Proposed workflow: define the task and dataset split; choose comparable baselines; fix preprocessing, model weights and numeric precision where applicable; implement and validate inference; benchmark under recorded conditions; report uncertainty and limitations.

| Metric | Unit / definition |
| --- | --- |
| Latency | ms per inference, with capture and preprocessing reported separately |
| Peak memory | bytes; internal RAM and external RAM separated where applicable |
| Model size | bytes of serialized weights and metadata |
| Task performance | task-specific metric on the same held-out test set |
| Energy | joules per inference, only with a validated measurement setup |

Record board revision, clock, compiler, dependencies, optimization flags, warm-up runs, sample size and repeatability. Changes in model, runtime or precision must be identified as potential confounders; language alone must not receive credit for combined changes.
