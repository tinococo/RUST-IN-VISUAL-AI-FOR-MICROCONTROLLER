# Results

No AI inference benchmarks have been reported yet. Keep raw measurements traceable to a protocol, code commit, model version and dataset split. Report failed runs and deviations alongside successful runs.

## Initial hardware diagnostic (2026-11-28)

| Metric | Reported result |
|---|---|
| Flash | 16 MB |
| PSRAM initialized | 8,388,608 bytes |
| Internal heap free initially | 73,744 bytes |
| Total heap free initially | 8,462,352 bytes |
| Memory test | PASS (1,048,576 bytes) |

These are preliminary diagnostic findings, not inference performance results. See the [bring-up journal](journal/posts/2026-11-28-esp32s3-bringup.md) and [setup guide](methodology/rust-esp32-setup.md). The repository results directory contains the selected terminal transcript and CSV. Exact local source revision remains unrecorded.
