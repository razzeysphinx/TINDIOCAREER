# Tindio Career — Design System

## Product character
An editorial, focused career workspace: calm, trustworthy, efficient and evidence-led. The interface should help a person make a decision, not look like a recruitment marketplace or an AI demo. Use one visual system across dashboard, discovery, saved jobs, applications, profile, assistant, reminders and settings.

## Design principles
- Product-specific visual choices, not a generic SaaS template.
- Clear information hierarchy: job title and company first; match evidence and uncertainty second; action third.
- Original source links and explicit application status are separate concepts.
- Unknown salary, location, eligibility and qualifications remain explicitly unknown.
- Prefer plain language, compact useful metadata and consistent page rhythm.
- One primary action per section; secondary actions remain visually quiet.
- Avoid decorative gradients, excessive shadows, nested cards, badge clutter, oversized rounded elements, AI-purple styling and unnecessary animation.
- No emoji used as functional icons. Current shell uses restrained text glyphs with adjacent labels; replace with licensed/local SVG icons only if they materially improve clarity.

## Color tokens
| Token | Value | Use |
|---|---|---|
| Ink | #172E29 | Primary text and dark navigation |
| Forest | #145944 | Primary action, links, active states |
| Forest hover | #1D7056 | Hover/focus treatment |
| Canvas | #F4F7F5 | Page background |
| Surface | #FFFFFF | Content surfaces |
| Border | #DBE5DF | Dividers and boundaries |
| Muted | #51665E | Supporting text |
| Soft | #EAF1ED | Subtle selected/notice background |
| Warning | #8A4B00 | Warning text |
| Warning background | #FFF4DF | Warning state |
| Error | #8D2424 | Error text |
| Error background | #FFF0EF | Error state |

Color must never be the only carrier of status; pair color with text. Validate all final text/background pairs against WCAG 2.2 AA, including focus, disabled, warning and error states.

## Typography
- Use the system sans-serif stack; no remote font downloads in the local MVP.
- Body 15px with 1.55 line height; headings 19–28px; metadata 12px; labels 13px.
- Use sentence case, concise labels and natural wrapping.
- Avoid all-caps except small, low-emphasis section kickers.

## Layout and spacing
- Desktop: 224px navigation rail and fluid content area with a 1440px maximum.
- Tablet: reduce rail and content padding; collapse split panels to one column.
- Mobile: navigation becomes a horizontal, scrollable top rail; forms and panels become single-column; comparison tables and Kanban boards scroll within their own region.
- Use a consistent 4/8/12/16/24/32px spacing rhythm.
- Surface radius 6–8px; borders over decorative shadows.
- Keep touch targets at least 44px where practical.

## Components
- Navigation: persistent labels, clear active state, keyboard-visible focus.
- Page heading: small context label, concise title, short description and one primary action.
- Stat: one metric, label and supporting context.
- Job card: role, company, location, salary only when disclosed, employment type, source, freshness/expiry, matching evidence, uncertainty and explicit source action.
- Status: textual badge with a consistent semantic palette.
- Filters: native labels and inputs, visible current values and clear/reset action.
- Application record: separate original source link from user-confirmed status; keep dates, recruiter fields, notes and status history together.
- Empty state: explain why it is empty and provide a useful next action.
- Error state: safe message, preserve user-entered values where possible and avoid silent failures.
- Destructive action: explicit confirmation and clear consequence.
- Documents: editable content, user review and manual download; never send or submit automatically.

## Interaction and accessibility
- Use native semantic HTML, associated labels, real links and forms, and no click-only decorative containers.
- Keyboard navigation must have visible focus. Provide a skip link and labelled navigation.
- Respect prefers-reduced-motion; the MVP uses no motion-dependent interaction.
- Ensure text reflows at 320–390px, browser zoom and user text scaling. Long URLs and labels must wrap or scroll safely.
- Status meaning must be written, not color-only.
- Preserve exact form input after validation errors wherever possible.
- Opening an application link never changes status. Moving into Applied or a later stage requires explicit user confirmation.
- No automatic employer submission, external AI transmission or email/Telegram notifications in W04.

## Loading, empty and failure states
- No live listing: explain source policy, freshness and the next permitted action.
- Expired source listing: retain only user-owned label and tracker details; do not display cached provider content.
- No profile: show discovery but explain that match ranking is limited.
- Unknown qualification: say unknown; do not imply qualified or unqualified.
- Source error: keep the rest of the workspace usable.
- Local reminder off: explain how to opt in.

## Responsive QA targets
Check 390px, 768px, 1024px and 1440px widths, plus keyboard-only navigation and reduced motion. The current implementation has responsive CSS and route-level HTML tests; real-browser screenshots, contrast measurement, screen-reader testing and browser interaction audit remain open W05 acceptance work.

## Design reference application
Reviewed public guidance from:
- UI UX Pro Max ([repository](https://github.com/nextlevelbuilder/ui-ux-pro-max-skill)): product-specific design systems, semantic tokens, resilient text, compact labels, contrast and responsive checks.
- Awesome DESIGN.md ([repository](https://github.com/voltagent/awesome-design-md)): maintain one explicit source of truth for visual tokens and rules.
- Impeccable ([repository](https://github.com/pbakaus/impeccable)): critique/audit/harden passes, avoid generic AI UI patterns, prioritize usability and error states.
- Taste Skill ([repository](https://github.com/Leonxlnx/taste-skill)): design screen-by-screen, keep one coherent system, use purposeful product UI, and verify in a real browser across widths.

These repositories are design references only. No third-party UI code, assets, screenshots, fonts or brand elements were copied into this project. Review licenses separately before any reuse.

## Release refinement
All eight navigation destinations visible in a two-row mobile grid, 44px minimum targets. Discovery places one filter at the top, collapsible job entry/import/requirements tools before results, clearly scoped filters and quiet deletion controls. Native details/summary requires no scripts. Dashboard has entry points and text-labelled stage counts; grouped tracker uses responsive lanes. Browser QA checks disclosure and mobile navigation.
