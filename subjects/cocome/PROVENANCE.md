# CoCoME data provenance (pinned)

External QoS exemplar for the MMSCORE evaluation. Vendored so the eventual
anonymized artifact is reproducible and does not reach out to a live repo —
same discipline as the iFS core pin.

## Source (pinned)

- **Repo:** https://github.com/cocome-community-case-study/models
- **Commit:** `2fba147ef739298f2b3035f34211acf5edb8d2c6` ("Update README.md")
- **Cloned:** 2026-08-18

## Vendored files

### `PCM4.0/` — the Palladio Component Model (numeric)
| file | what it provides |
|---|---|
| `cocome.repository` | SEFFs with numeric resource demands (the demand values) |
| `cocome.usagemodel` | OpenWorkload with inter-arrival time (arrival rate) |
| `cocome.resourceenvironment` | processing rates (all active resources = 1.0) + network links |
| `cocome.qmldeclarations` | the QoS contract: response-time dimension, **Mean** aspect |
| `cocome.system`, `cocome.allocation`, `cocomeTypes.repository` | assembly / deployment context |
| `readme.txt` | upstream notes |

### `kieker/` — measured monitoring traces (the uncertainty source)
| file | records | what it provides |
|---|---|---|
| `kieker-sale-loop-10-times.dat` | 12522 lines | 299 end-to-end sale transactions + per-operation durations (primary) |
| `kieker-all-valuable-calls-1-sale.dat` | — | single curated sale, all calls |
| `kieker-all-valuable-calls-2-sale.dat` | — | single curated sale, all calls |
| `kieker.map` | — | `$N` → Kieker record-type map (decodes the `.dat` event types) |

## Measured facts extracted (see the importer for the exact reduction)

- **End-to-end sale response time** (299 traces): mean 12.7 ms, std 37 ms,
  p95 70 ms, max 495 ms. The heavy tail (p95 ≫ mean) is the queueing/contention
  signature — the reason the response-time model is non-affine (Gate B).
- **Per-operation measured durations** (ms, mean ± std): `invokeInContext`
  5.54 ± 13.2, `execute` 4.99 ± 12.5, `checkedExecute` 4.94 ± 12.5,
  `activateNamedSession` 0.35 ± 1.74, `activate` 0.30 ± 1.68, plus lighter ops.
  These spreads are the **measured** generator radii of the demand uncertainty
  sources — nothing is assumed.

## Certified bound `T` (a design decision, recorded here)

The QML names response-time with a **Mean** aspect, but MMSCORE certifies a
worst-case/percentile **bound** `RT ≤ T`. That is legitimate: a certified limit
is *chosen* (like a physical safety limit), not measured — what must be real is
the uncertainty (the demands + Kieker spreads above), and it is. `T` is set so
the nominal configuration satisfies it with margin; the exact value and its
derivation are recorded by the importer alongside the nominal RT it must clear.
