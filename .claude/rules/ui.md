---
paths:
  - "src/**/ui/**"
  - "**/streamlit_app.py"
  - "**/pages/*.py"
  - ".streamlit/**"
  - "design-system/**"
  - "**/*.{html,css,scss,js,jsx,ts,tsx,vue,svelte,jinja,j2,qss}"
---

# UI work

- One design system per product: `design-system/<product>/MASTER.md`, page overrides in
  `pages/<page>.md`. Read it before styling. If none exists, call the Skill tool with
  "ui-ux-pro-max" and create one with `--design-system --persist -p "<product>" --output-dir
  <repo root>`. Use only its colors, fonts and spacing; don't invent new ones.
- A new screen whose layout PRD.md doesn't fix: show two or three layouts as ASCII wireframes in
  AskUserQuestion previews, then build the one the user picks.
- Native first: the stack's own components and theme before custom CSS or JavaScript. Streamlit:
  theme from MASTER.md in `.streamlit/config.toml` `[theme]`, layout with `st.columns`, `st.tabs`,
  `st.form` and `st.dialog`, no styling through `unsafe_allow_html`.
- Every input has a visible label, text contrast is at least 4.5:1, everything works by keyboard,
  color never carries meaning alone, and errors appear next to their field.
- Done means seen: run the app (the `run` skill launches and drives it), look at the changed
  screen, and check it against ui-ux-pro-max's rules: `references/quick-reference.md` sections 1-3
  for web, Streamlit and desktop, `references/pro-rules.md` for native mobile. Report what you
  looked at.
