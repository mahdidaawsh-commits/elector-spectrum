# ElectorSpectrum

**Exact weighted-coalition counts from independently reconciled public records.**

[Contract](contracts/elector_spectrum.py) · [Direct tests](tests/direct) · [Submission](SUBMISSION.md)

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

## Checks

```sh
python -m pip install -r requirements-dev.txt
genvm-lint download --version v0.2.16
genvm-lint check contracts/elector_spectrum.py
python -m pytest tests/direct -q
npm ci
npm run preflight
```

The preflight reads both official sources and recomputes the spectrum by grouped binomial expansion. The StudioNet runner verifies deployed source bytes, finalized receipts, weight bands, and pivotal counts against direct excluded-coalition calculations.
