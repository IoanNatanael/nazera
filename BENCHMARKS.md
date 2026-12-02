# Benchmark governance — public regression versus blind evaluation

## Current public suite

The published engineering-advanced-2.1 suite (E01–E12) and historical fixtures are accessible in Git. Its prompts, reference solutions, graders and tests may be read or memorized by models or people. Consequently, its scores are useful for reproducible regression, integration checks and comparative observations under specified conditions, **not an uncontaminated intelligence ranking or independent generalization measurement**.

Do not retroactively label this suite private, rewrite previous scores, erase historical records, or silently change its version. Existing approvals are retained as public-suite routing evidence, not proof of unseen problem-solving ability. Distinguish model output, delivery status, automated score, manual grade and profile approval.

## Private blind evaluation — separate trust boundary

Use a separate private repository (proposed name nazera-benchmarks), with restricted maintainer access. Keep it outside the public checkout. Do not give the evaluated model or its retrieval tools access to that repository, grader, hidden tests or reference answers. A public repo's previously published tests can never become reliably secret again.

Private repository creation, hidden test authoring and actual private evaluations are **not completed by v0.12.1**. The public application does not load a private evaluator, and no secret files are shipped. This separation is a policy and interface boundary; a separate evaluation runner must be designed and reviewed before use.

Protocol:
1. Generate genuinely new problems, hidden cases and independent numerical references in the private boundary. Freeze suite/version, test IDs, reference checks and evaluation rules before candidate execution.
2. Export only the problem and permitted input data to the test subject. Use fresh contexts, no repository access to evaluator, consistent tool permissions and budgets; record exact model/version, configuration and exposure.
3. Collect raw answers locally; execute candidate code in the existing isolated lab or a reviewed evaluator boundary. Never execute arbitrary candidate programs on the host. Review manual aspects blind where practicable.
4. Record failures, abstentions, timeouts and scores separately. Release only authorized aggregate results and a sanitized manifest with private suite ID/version, sample count, configuration and uncertainty; not hidden cases, prompts containing secrets, references or raw private outputs.
5. Keep private evaluation results separate from public regression profiles and approvals. Do not merge their scores into the existing suite or auto-approve routing roles.

The public CI never reads a private suite, never requires secrets and never runs live model campaigns. See [SECURITY.md](SECURITY.md) and [ROADMAP.md](ROADMAP.md).
