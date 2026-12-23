# NZ119 H08 review coverage

Independent candidate on NZ114 77eaf4877dc844351c3194a1b292796cab3b3f55. Restricted, free only, Learning OFF. H07 excluded.

The adapter builds a local SHA-256 receipt over mission and review action IDs, route and family, claim, ordered evidence IDs, manifests, view audit, exact prepared prompt and returned text. Reviewer JSON supplies only verdict and findings. The receipt stays outside the metadata export and the existing prompt. It assumes trusted application state and does not authenticate against a local writer able to replace both state and files.

The latest matching claim and ID set controls eligibility. Reordering, duplicates, missing receipts, changed fragments or responses, and director or transitive producer families cannot qualify. Only complete calculate, isa or delegate text with exactly the step's action.json and result.txt can qualify. Other kinds, additional content including CSV, and excerpts remain UNCONFIRMED. Existing artifact integrity checks still apply even for optional review.

Required finish refuses an ineligible review. Optional finish records completed_unreviewed. Coverage concerns prepared adapter input only. It establishes neither cognitive examination nor scientific validity.

## Validation log

Windows Python 3.13, isolated RSA_DATA, restricted policy, mock invoke and credential registry, audit hook denying socket events, SQLite connect and subprocess events. One unittest suite, test_nz119_review_coverage.py. No provider, real database, network integration, CI or deployment.

- First staged tree before and after 49bb0b339344388184e60f7ead89b119ab6b67fa. Exit 1, 15 PASS and test_optional ERROR (KeyError 'usage' in mock journal result). Corrected only the mock terminal return value.
- Rechecked index and reran same suite. Tree before and after 959bc90bdaff96470d7425e6f14af7b85ccf9724. Exit 0, 16 PASS in 4.234s. Only this log changed after the run.
- PASS for complete text, truncation, omitted CSV content, identity, digest, fragment, claim, legacy, latest revise, latest incomplete, transitive family, missing response, unknown scope, required finish, optional completed_unreviewed and metadata export.
- Both staged trees passed Python compilation, diff whitespace and staged Gitleaks checks.

Next step is independent inspection of the exact candidate. Require unchanged egress, no fallback to older passes and confirmation of all 16 outcomes before considering integration.
