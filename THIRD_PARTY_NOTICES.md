# Third-party notices

Code or text copied into this repository from other projects, with source and license. Dependencies
installed through `uv` are not listed here; their licenses ship with the packages. The pinned
commit of each vendored skill is in [.claude/skills.toml](.claude/skills.toml).

## Matt Pocock's skills
- Used in: `.claude/skills/grilling`, `grill-me`, `handoff`, `tdd`, `codebase-design`,
  `diagnosing-bugs`
- Source: https://github.com/mattpocock/skills
- License: MIT, Copyright (c) 2026 Matt Pocock

## Superpowers
- Used in: `.claude/skills/receiving-code-review`
- Source: https://github.com/obra/superpowers
- License: MIT, Copyright (c) 2025 Jesse Vincent

## Ponytail
- Used in: `.claude/skills/ponytail`, `ponytail-review`, `ponytail-audit`; the rules under
  "Smallest change" in `AGENTS.md` are condensed from `skills/ponytail/SKILL.md`
- Source: https://github.com/DietrichGebert/ponytail
- License: MIT, Copyright (c) 2026 DietrichGebert

## UI UX Pro Max
- Used in: `.claude/skills/ui-ux-pro-max`
- Source: https://github.com/nextlevelbuilder/ui-ux-pro-max-skill
- License: MIT, Copyright (c) 2024 Next Level Builder

## Example documents
Sample inputs in `examples/` for manual checks; not used by the tests.
- `StrlSchV.pdf`: Strahlenschutzverordnung, from https://www.gesetze-im-internet.de (Bundesamt
  für Justiz), as of 23.10.2024. Official work (amtliches Werk, § 5 UrhG), not copyrighted.
- `sample-tables.pdf`: "Design and build accessible PDF tables, sample tables", Ted Page, 2012.
  License: not verified.
- `embedded-images-tables.pdf`: one page of O. Sanni et al., Data in Brief 22 (2018) 451-457,
  doi:10.1016/j.dib.2018.11.134, Elsevier. License: not verified.

## MIT License text

Applies to each source above, with its copyright line:

```
Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
