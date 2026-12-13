# Full-parameter training

The trainer loads an unquantized causal language model, verifies the expected multi-billion parameter count and marks every model parameter trainable. If the trainable count differs from the total count, preflight fails.

The current executable objective is causal language modeling over one shuffled mixed stream of licensed corpus text and approved teacher demonstrations. Preference optimization and reward-based learning are not enabled or claimed.

The dataset builder rejects unreviewed teacher answers, unapproved provider terms, missing provenance, unsupported objectives and unlicensed corpus records. It can oversample weaker domains using controller-provided domain weights.

A 60-minute cycle is an optimization time budget, not training from random initialization. Full-parameter 4B training requires suitable GPU memory and should use FSDP/ZeRO when distributed sharding is needed.

The data builder preserves source provenance and samples within each objective using adaptive domain weights.
