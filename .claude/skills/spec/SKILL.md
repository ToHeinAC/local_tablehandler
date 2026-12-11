---
name: spec
description: Shape an idea into PRD.md. Grills you, cuts scope to the smallest useful version, sets up the design system when there is a UI, then writes the spec.
argument-hint: "<what you want, in one or two sentences>"
disable-model-invocation: true
---

Turn `$ARGUMENTS` into `PRD.md`, the spec Claude builds and reviews against. The user decides;
finding facts is your job.

1. Read `PRD.md`, `AGENTS.md` and the code the idea touches.
2. Call the Skill tool with "grilling" and grill the user until the frontier is empty. Argue scope
   like a lazy senior developer: every feature, option and milestone must serve the goal. Propose
   the smallest version that does the core job; the rest becomes a non-goal.
3. If the product has a user interface, settle its product type, audience and stack in the
   grilling. If `design-system/` doesn't exist yet, call the Skill tool with "ui-ux-pro-max" and
   create one with `--design-system --persist -p "<product>" --output-dir <repo root>`. For each
   main screen, show two or three layouts as ASCII wireframes in AskUserQuestion previews and put
   the chosen one in the milestone that builds the screen.
4. Write `PRD.md` and keep its headings. If it already describes the product, add or change
   milestones instead of rewriting it. Each milestone is a vertical slice that works end to end;
   each acceptance criterion is observable and becomes a test; edge cases are named with their
   intended behavior; new status lines say `planned`.
5. Summarize the milestones and non-goals in at most five lines and ask the user to approve or
   edit them. Then offer `/commit-git`.
