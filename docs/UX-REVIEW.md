# Proof-first UX review

## What we saw

1. **Homepage:** the dark atlas, typographic hierarchy, and proof card are distinctive enough to keep. The visible 3 → 1 is the strongest argument for opening the project. In the earlier preview the number was described as “first scope effects” and scanning the catalog was the primary action, although the core product was the proof.
2. **Case page:** the first visible screen spent space on the title and invariant, and the numeric result was below them. A visitor from a shared case link should not have to scroll or read JSON to understand the result.
3. **Catalog:** search and engine filters work together. There was no visible single action to clear both.

## Implemented

- Give the example one primary CTA and make catalog browsing secondary. Name the measured quantity in normal English. Keep the existing palette and restrained motion.
- Put a comparable, clearly labeled broken/fixed result in the header on all ten cases. The values come from the same generated observations as the JSON evidence, not a hard-coded demo. Keep the invariant, repeatable steps and full evidence available below it.
- Reset both catalog filters using one keyboard-accessible action and return focus to search. The full static catalog works without JavaScript.
- Name CSS and JavaScript by their content fingerprint to prevent cached scripts from mismatching new HTML. Keep old asset aliases for previously cached pages.
- Preserve direct case routes, local-only scripts/assets, evidence downloads and the contribution paths.

## Next phase: independent first-use validation

- Invite three new readers, including at least one on mobile and one who navigates with a keyboard. Send the homepage or shared case link with no instructions about where to click.
- Record whether each person can explain what 3 → 1 measures, find both evidence files, and locate local-run commands without help. Target a correct explanation within 30 seconds for all three, and a completed clean-checkout run for at least two. These are acceptance targets, not measured today.
- Verify viewport widths 360, 390, 768 and desktop, 200% zoom, contrast, visible focus, reduced motion, no-JS core flow, and link/download targets. An automated check or visual screenshot cannot replace keyboard and screen-reader review.
- Fix repeated blockers and document the evidence; do not hold the release for cosmetic motion, decorative gradients, or new component libraries. Record independent outcomes in [the acceptance issue](https://github.com/Parsa-Emami/backend-failure-atlas/issues/7) before tagging a stable release.
