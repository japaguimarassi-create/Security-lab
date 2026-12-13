# Continuous controller

The controller serializes training cycles, runs each mixed-stream training window for 3,600 seconds, evaluates the candidate and promotes only candidates that pass absolute and regression thresholds.

Rejected candidates never replace the stable checkpoint. The next cycle reduces the learning rate and increases the sampling weight for the weakest measured domain. The loop stops after the configured number of consecutive non-improving cycles or after an operator stop request.

The continuous runner records per-cycle datasets, metrics, evaluation reports and a stable-checkpoint manifest. It continues model weights from the last promoted checkpoint; optimizer state is reinitialized for each cycle.
