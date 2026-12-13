# Evaluation gates

The evaluator runs a deterministic private holdout and reports overall and per-domain scores. Supported graders are exact match, contains, numeric tolerance and regular expression.

Promotion requires at least the configured number of holdout examples, an absolute overall score floor, a minimum score in every measured domain, a minimum improvement over the previous stable checkpoint and no unacceptable domain regression.

The holdout must never be mixed into training data. For broader public comparisons, run a separate benchmark harness and record its exact version and configuration; a deterministic private grader is not a substitute for MMLU-Pro, GPQA, LiveCodeBench or other published benchmarks.
