# NEXUS Recipe Field Allowlist

NEXUS recipes are descriptive package metadata, not an installer language. The host validator accepts only:

- `id`, `version`, `archive_format`, `target`, `files`;
- optional `requires` and `post_install`.

Unknown keys are rejected instead of silently ignored. In particular, fields that look executable or override destinations (for example `command`, `script`, `execution_enabled` or `target_path`) cannot be smuggled into a recipe and mistaken for supported behavior.

The validator still normalizes the accepted recipe into a non-executable structure with `execution_enabled: false`. It does not extract archives, write memory cards, mount devices or execute post-install commands. Device-writing functionality requires a separately reviewed transaction implementation, explicit user confirmation and recovery tests.

## Acceptance

The host regression suite proves that the documented recipe shape remains accepted and unknown executable/target-override fields fail closed. It does not prove installation on a PS2.
