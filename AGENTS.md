# Kaggle Wrapped

When a user asks to create, refresh, restyle, or export a Kaggle Wrapped report or card, automatically use the [Kaggle Wrapped skill](.agents/skills/kaggle-wrapped/SKILL.md). For every such request, also read and apply `$sparse-signal-design` if it is installed, even when the user omits the style name. For ordinary report generation, the included Sparse Signal renderer works without a separate installation.

Use the same renderer and computed results for every export. Keep personal reports, credentials, and browser data out of commits.
