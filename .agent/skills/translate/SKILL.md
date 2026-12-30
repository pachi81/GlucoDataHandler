---
name: translate
description: Translates new or modified entries from common/src/main/res/values/strings.xml (English) into target language strings.xml files inside the common module economically, with proper apostrophe escaping and zero commentary.
---

# App Translation Rules
- **Fixed module & source file:** All translations exist exclusively in the `common` subproject. Always use `common/src/main/res/values/strings.xml` (English) as the source of truth, and edit only target `common/src/main/res/values-<lang>/strings.xml` files. Do not check other modules like `app`.
- **Read file tails only:** NEVER read entire `strings.xml` files. Only read the last 15–20 lines of the source and target `strings.xml` files.
- **No project scans or builds:** Do not search Kotlin/Java files and never execute a build.
- **Android XML Escaping (CRITICAL):**
  - Escape every single quote / apostrophe with a backslash (`\'`), especially in French (e.g., `l\'utilisateur`, `d\'accord`, `n\'est pas`).
  - Preserve Android formatting placeholders (`%1$s`, `%d`, `\n`) exactly as in the English source string.
- **Special handling for pl and ja:** As these languages are checked by native speakers, please add englisch version as comment over the translated version, too. 
- **No output commentary:** Do NOT write any explanations, summaries, or comments in the chat. After editing the files, reply exclusively with a single word: `Done.`
