\### Code quality bar
- \*\*No dead code.\*\* Nothing half-wired or kept "just in case".

\- \*\*Clean, logical architecture.\*\* Each piece lands in the layer and component where it belongs (core IR vs extension pack vs BFF vs front). No logic smuggled into controllers, entities, config or components.

\- \*\*No senseless duplication.\*\* Shared behaviour is extracted, not copy-pasted to change three lines. Intentional duplication needs one line saying why.

\- \*\*No controversial one-offs.\*\* Follow the patterns already used in that component. A new library, style or paradigm is a decision to raise with the user, not to slip in.

\- \*\*Comments and docs earn their place.\*\* Remove stale or obvious ones. What stays is short and explains \*why\*, not what the signature already says. No changelogs in comments.

\- \*\*No crutches.\*\* No magic numbers, thresholds or prompts hardcoded where configuration belongs. No sleeps, retries or catch-all handlers papering over a real bug. Types say what a value is, not what quiets the compiler.

## Git Commits

\- NEVER include `Co-Authored-By` trailers (or any AI/Claude attribution) in git commit messages.

\- Keep commit messages strictly clean


