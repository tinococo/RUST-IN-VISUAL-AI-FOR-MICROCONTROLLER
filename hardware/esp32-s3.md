# ESP32-S3 platform characterization — Issue #9

**Session:** 2026-11-28 (Peru, UTC−05:00). Serial upload timestamps are 2026-11-29 UTC. **Evidence:** operator-provided terminal output and confirmation of Hello World execution. **Status:** initial bring-up, not final platform qualification.

| Parameter | Observed or configured |
|---|---|
| Chip | ESP32-S3 revision v0.2 |
| Crystal | 40 MHz (not CPU frequency) |
| Flash | 16 MB, reported by espflash and bootloader |
| PSRAM | 8,388,608 bytes (8 MiB), initialized in Octal SPI mode |
| Module | WROOM-1/1U Octal PSRAM selected in generator; exact printed module identifier not independently inspected |
| CPU | CpuClock::max() configured; actual frequency not independently measured |
| PSRAM vendor/device | 0x0D (AP), 0x02 generation 3 |
| PSRAM density/good-die | 64 Mbit / Pass |
| PSRAM read latency | 10 cycles, fixed (reported setting, not measured access time) |
| PSRAM burst | Hybrid Wrap, 32 bytes |
| PSRAM voltage | 3 V reported |
| Internal heap | 73,744 bytes reserved and free at start |
| External heap | 8,388,608 bytes registered and free at start |
| Total heap | 8,462,352 bytes free at start |
| Diagnostic application image | 97,952 bytes of 16,384,000-byte app partition (0.60% reported) |
| Memory test | PASS, 1,048,576 bytes |

The internal heap is only the region registered with the allocator, not total on-chip SRAM. Flash capacity is not equivalent to the available application partition. The selected module profile is consistent with the reported memory, but the board marking, pinout, camera connection and usable DMA buffers still need verification.

The diagnostic used a dynamically allocated byte vector and a repeating pattern. Because it exceeds the entire internal heap, the successful allocation is evidence of usable external memory in this configuration; it does not constitute a full-memory stress test or a memory bandwidth benchmark.

See [diagnostic transcript](../results/esp32s3-bringup-2026-11-28.txt), [measurements](../results/esp32s3-bringup-2026-11-28.csv) and [setup guide](../firmware/README.md). No AI inference, latency, power or accuracy has been measured.
