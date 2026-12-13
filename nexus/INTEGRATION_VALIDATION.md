# NEXUS integration validation

This branch exists only to validate the complete NEXUS foundation after all seven feature modules have been integrated.

The validation target is the full foundation tree, not an isolated feature branch. CI must compile every NEXUS Python module and script, check both browser JavaScript entry points, validate the default configuration, and run every NEXUS unit test.

No model download or GPU training is expected in CI. Full-parameter training and quality certification remain separate GPU-worker operations.

Validation is rerun against the current foundation head after model selection and GPU-memory preflight changes.

Validation includes the persistent GPU inference worker and the Vercel-to-worker proxy contract.
