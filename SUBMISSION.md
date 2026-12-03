# ElectorSpectrum

**Category** · Intelligent Contracts

ElectorSpectrum turns independently verified apportionment records into an exact weighted-coalition oracle. It counts all hypothetical jurisdiction blocs at each vote total, reports how many coalitions of each size reach the 270-vote quota, and evaluates how many otherwise-losing coalitions become winning when a specified jurisdiction is added.

The leader and validators each fetch the National Archives allocation and the Census House apportionment. Each independently reconstructs and checks the weight of all 51 jurisdictions, then computes and compares the entire coefficient profile. A change to individual weights matters even when the national total stays constant.

The contract uses an integer generating function and exact polynomial division. Tests cover complement symmetry, tied coalitions, pivotal additions, table disagreement, and incomplete evidence. The replay tool independently expands grouped factors and checks pivotal counts by excluding the jurisdiction directly.

The finalized StudioNet profile counted 1,117,385,292,262,622 hypothetical coalitions at or above 270 and found a minimum winning size of 12 blocs. Live views independently reproduced three weight bands and three pivotal counts.

- [Repository](https://github.com/mahdidaawsh-commits/elector-spectrum) · [GenVM checks](https://github.com/mahdidaawsh-commits/elector-spectrum/actions/runs/47052839417)
- [StudioNet contract](https://explorer-studio.genlayer.com/address/0x6141Ecc81622bf06647a8DABDDb3b6A070Ab2Da3) · [Deployment](https://explorer-studio.genlayer.com/tx/0x05ee0806946c7785338810e6cf16ed1591a5a2aa99a206c5518d79c1f42c25b8) · [Spectrum compilation](https://explorer-studio.genlayer.com/tx/0x36fe6cf62c08c95ecf014b3bd9659f0ec062111956d6dc7e6573ed2cc3943ddd)
- [Proof journal](https://github.com/mahdidaawsh-commits/elector-spectrum/blob/main/proofs/studionet.json) · [Hosted verification](https://github.com/mahdidaawsh-commits/elector-spectrum/actions/runs/47053796883)
