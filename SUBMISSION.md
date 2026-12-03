# ElectorSpectrum

**Category** · Intelligent Contracts

ElectorSpectrum turns independently verified apportionment records into an exact weighted-coalition oracle. It counts all hypothetical jurisdiction blocs at each vote total, reports how many coalitions of each size reach the 270-vote quota, and evaluates how many otherwise-losing coalitions become winning when a specified jurisdiction is added.

The leader and validators each fetch the National Archives allocation and the Census House apportionment. Each independently reconstructs and checks the weight of all 51 jurisdictions, then computes and compares the entire coefficient profile. A change to individual weights matters even when the national total stays constant.

The contract uses an integer generating function and exact polynomial division. Tests cover complement symmetry, tied coalitions, pivotal additions, table disagreement, and incomplete evidence. The replay tool independently expands grouped factors and checks pivotal counts by excluding the jurisdiction directly.
