# Design system

The DrawMark UI is a small set of Tailwind tokens and ten primitive components. Tokens are declared in `frontend/tailwind.config.js`; primitives live in `frontend/src/components/ui/` and re-export from `index.ts`.

---

## Color tokens

| Family | Token | Hex | Use |
|---|---|---|---|
| **Ink** (text + dark UI) | `ink-950 / 900 / 800 / 700 / 600` | `#0B1220 #111827 #1F2937 #374151 #4B5563` | Body text, dark sidebar, headings. Pair `ink-950` with `paper-0` text for contrast. |
| **Paper** (surfaces) | `paper-0 / 50 / 100 / 200` | `#FFFFFF #F8FAFC #F1F5F9 #E2E8F0` | Card backgrounds, page background, borders. |
| **Brand** | `brand-50 / 100 / 400 / 500 / 600 / 700` | `#EEF0FF #DDE0FF #7C7AFF #5E5BFF #4E4BE6 #3F3CCC` | Primary buttons, focus rings, links. `brand-500` is the canonical "DrawMark blue-purple". |
| **AI signature** | `ai.from / via / to` | `#7C3AED → #5E5BFF → #06B6D4` | Used **only** on AI-generated surfaces. See "AI gradient" below. |
| **Status** | `status.pass / fail / pending / advisory` | `#16A34A #DC2626 #F59E0B #0EA5E9` | Compliance-item status, review result chips. |
| **Severity** | `severity.critical / major / minor / advisory` | `#DC2626 #F97316 #EAB308 #3B82F6` | Compliance-item severity dots. |
| **Standard** | `standard.ibc / ada / nfpa / ashrae` | `#475569 #0D9488 #DC2626 #15803D` | Code-standard badges (one color per canonical standard). |

---

## AI gradient signature

A 135° linear gradient is reserved for AI-generated content. Declared as `bg-ai-gradient` in `tailwind.config.js`:

```css
background-image: linear-gradient(135deg, #7C3AED 0%, #5E5BFF 50%, #06B6D4 100%);
```

Use rules:
- **Always** apply to the `AIGenerated` primitive (`components/ui/AIGenerated.tsx`) — it wraps any AI summary, AI permit conditions, AI complexity chip, or AI risk score with a subtle border-tint + a tiny gradient sparkle icon.
- **Never** apply to deterministic / rule-engine output. Compliance items produced by `compliance_engine.run_all_checks` are *not* AI — they go through the standard `Card` primitive without the gradient. This boundary preserves the visual signal "this came from an LLM".
- **Pair with `ai-pulse-glow`** animation when the surface is actively rendering (loading state on AI summary regeneration).

---

## Typography

Three font families, declared in the Tailwind theme:
- `font-display` — Inter Display, Inter fallback. Used on KPI tile numbers and h1/h2.
- `font-sans` — Inter. Body, buttons, table cells.
- `font-mono` — JetBrains Mono. Permit numbers (`BP-2026-10001`), code sections (`IBC §1005.1`), API responses in the developer overlay.

Type scale: stick to Tailwind's defaults (`text-xs` 12 / `text-sm` 14 / `text-base` 16 / `text-lg` 18 / `text-xl` 20 / `text-2xl` 24 / `text-3xl` 30). KPI numbers use `text-3xl font-display font-semibold`.

---

## Spacing

Tailwind's default scale (4-px grid). House rules:
- Card padding: `p-6` (24px) on desktop, `p-4` (16px) on mobile.
- Gap between cards in a grid: `gap-4` (16px).
- KPI tile internal gap: `gap-1` between label/value, `gap-3` between tile and delta indicator.
- Vertical rhythm: `space-y-6` between major sections inside a page.

Shadows:
- `shadow-card` — default surface
- `shadow-pop` — popover / dropdown
- `shadow-glow` — focus ring on inputs
- `shadow-ai` — hover state on AI surfaces

---

## Primitives (`components/ui/`)

| Primitive | Purpose | Notes |
|---|---|---|
| `Button` | Primary / secondary / ghost / danger variants. `ButtonVariant` + `ButtonSize` types exported. | Use `<Button variant="primary">` not raw `<button>`. |
| `Card` | Container with shadow + radius. | Compose: `<Card><Card.Header /><Card.Body /></Card>` (when split). |
| `Badge` | Pill with `BadgeTone` colorway. | Tone maps to `status` / `severity` / `standard` token families. |
| `StatTile` | KPI tile — label + value + optional delta. `StatAccent` controls the trim color. | Used on the dashboard four-tile row. |
| `AIGenerated` | Wraps AI output with the gradient signature + provenance tooltip. | Reads `ai_source` + `ai_model` from props. |
| `RiskGauge` | Half-arc gauge for `ai_risk_score` (0–100). | Pair with the `ai_complexity` label below. |
| `EmptyState` | Icon + headline + CTA for empty lists. | Used in Projects / Reviews / Annotations panels. |
| `Skeleton`, `SkeletonRow`, `SkeletonStatTile` | Shimmer placeholders. | Animation: `animate-shimmer`. Use during initial `useEffect` fetch. |
| `Spinner` | 16/20/24px sizes. | Inline loading indicator. |
| `ErrorBoundary` | React error boundary with fallback UI. | Wrap each page once at the route boundary. |

Add new primitives in `components/ui/`, re-export from `index.ts`, and document them here. Page-specific composites live in `components/` (not `components/ui/`).

---

## Do / Don't

**Do**
- Use design tokens. `bg-paper-50`, not `bg-[#F8FAFC]`.
- Use semantic colors. Compliance fail → `status.fail` / `severity.critical`. Never raw red.
- Wrap every AI output in `<AIGenerated>`, including the mock fallback (provenance is still visible).
- Use `font-mono` for permit numbers + code sections everywhere.

**Don't**
- Don't reach for arbitrary Tailwind values (`bg-[#123]`). Add a token instead.
- Don't apply the AI gradient to non-AI surfaces. The mock fallback still uses it because the *route* is AI; the deterministic compliance engine items do not.
- Don't introduce a second toast library. We use `react-hot-toast` with the global config in `App.tsx` (bottom-right, 3s).
- Don't add icons outside `lucide-react`. If you need a missing glyph, file an issue first.
