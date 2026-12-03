# ElectorSpectrum

**Exact weighted-coalition counts from independently reconciled public records.**

[![GenVM checks](https://github.com/mahdidaawsh-commits/elector-spectrum/actions/workflows/checks.yml/badge.svg)](https://github.com/mahdidaawsh-commits/elector-spectrum/actions/workflows/checks.yml)
[Contract](contracts/elector_spectrum.py) · [Direct tests](tests/direct) · [Submission](SUBMISSION.md)

[StudioNet contract](https://explorer-studio.genlayer.com/address/0x6141Ecc81622bf06647a8DABDDb3b6A070Ab2Da3) · [Proof journal](proofs/studionet.json) · [Hosted verification](https://github.com/mahdidaawsh-commits/elector-spectrum/actions/runs/47053796883)

ElectorSpectrum answers questions about a weighted decision without listing all its possible coalitions. It uses the 2020 apportionment to model the 50 states and District of Columbia as 51 hypothetical blocs. Each bloc contributes its full weight, including Maine and Nebraska.

```mermaid
flowchart LR
    N[National Archives elector counts] --> R[Reconcile every jurisdiction]
    C[Census House seat counts] --> R
    R --> P[Count coalitions by weight and size]
    P --> E{Independent validator agreement}
    E --> B[Query inclusive weight bands]
    E --> S[Count pivotal additions at any quota]
```

## Consensus

The first successful `compile()` fetches the National Archives allocation and the Census historical House apportionment in each node's nondeterministic block. Every validator independently checks all 51 allocations. The Census side adds two Senate seats per state and three electors for the District of Columbia. The normalized tables must match exactly and sum to 538. Each validator then recomputes the exact counts and compares the whole canonical profile with the leader. A mismatched table leaves the instance uncompiled. [National Archives allocation](https://www.archives.gov/electoral-college/allocation) · [Census historical apportionment](https://www.census.gov/data/tables/time-series/dec/apportionment-data-text.html) · [GenLayer equivalence](https://docs.genlayer.com/developers/intelligent-contracts/equivalence-principle)

## Coefficient queries

Each bloc of weight `w` contributes a factor `1 + x·y^w`. The coefficient of `x^k·y^v` in the product counts coalitions with `k` blocs and `v` votes. The contract stores the histogram by vote total and the counts by bloc size for the documented quota of 270. It evaluates all `2^51` possible subsets through integer coefficients.

To count pivotal additions for a bloc, the contract divides the weight polynomial by that bloc's factor `1 + y^w`. The count is the sum of the resulting coefficients from `quota − w` through `quota − 1`, bounded below by zero. Each such coalition falls short without the bloc and meets the quota when it is added. This count uses equal weighting across coalitions.

| Method | Result |
| --- | --- |
| `compile()` | Publish the reconciled weights, evidence digest, full weight histogram, and majority counts. |
| `profile()` | Read the published coefficient profile. |
| `count_band(lower, upper)` | Count coalitions in an inclusive vote band from 0 through 538. |
| `pivotal(jurisdiction, quota)` | Count coalitions for which that jurisdiction changes the outcome at a quota from 1 through 538. |

## StudioNet proof

The smallest coalition that reaches 270 in the compiled bloc model has 12 jurisdictions. The runner verified the full profile, all three vote bands below, and three pivotal-count queries against independent calculations. Both transactions finalized with 3 of 5 agree votes. [Deployment](https://explorer-studio.genlayer.com/tx/0x05ee0806946c7785338810e6cf16ed1591a5a2aa99a206c5518d79c1f42c25b8) · [Spectrum compilation](https://explorer-studio.genlayer.com/tx/0x36fe6cf62c08c95ecf014b3bd9659f0ec062111956d6dc7e6573ed2cc3943ddd)

| Vote band | Coalitions |
| --- | ---: |
| 0–538 | 2,251,799,813,685,248 |
| Exactly 269 | 17,029,229,160,004 |
| 270–538 | 1,117,385,292,262,622 |

## Checks

```sh
python -m pip install -r requirements-dev.txt
genvm-lint download --version v0.2.16
genvm-lint check contracts/elector_spectrum.py
python -m pytest tests/direct -q
npm ci
npm run preflight
npm run verify
```

The preflight reads both official sources and recomputes the spectrum by grouped binomial expansion. The StudioNet runner verifies deployed source bytes, finalized receipts, weight bands, and pivotal counts against direct excluded-coalition calculations.
