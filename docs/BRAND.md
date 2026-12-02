# IDink brand guide

The palette is sampled from the IDink logo. Tokens are defined in
`frontend/src/styles/brand.css`; components use those tokens and the shared
`.btn` and `.card` classes instead of hard-coded logo colours.

## Palette

| Token | Value | Use |
|---|---|---|
| `--idink-navy` | `#071F3C` | Page text in light mode, wheel background, blue button hover |
| `--idink-blue` | `#073C7F` | Primary buttons, headings, table headers |
| `--idink-blue-bright` | `#559CE6` | Focus rings and links on dark surfaces |
| `--idink-orange` | `#F07819` | Key actions, selected state, and draw marker |
| `--idink-orange-light` | `#F99D35` | Orange hover and landed pool |
| `--idink-orange-deep` | `#C44A0D` | Pressed state and thin underlines |
| `--idink-silver` | `#B8B8BB` | Borders, dividers, and wheel rim |
| `--idink-white` | `#FFFFFF` | Text on blue and navy, light-mode surfaces |
| `--idink-danger` | `#B42318` | Errors and destructive actions only |

## Rules

- Use orange sparingly, for one key action or selected state per screen.
- Text on orange is navy, never white. White text is suitable on blue and navy.
- Errors and warnings use the danger token, not orange.
- Light and dark mode follow the system setting. Use semantic surface and text
  tokens instead of fixed background and text colours.
- The draw wheel stays navy and blue in both modes.
- The app is offline. Use the system font stack and do not load web fonts.

## Logo

`frontend/src/assets/idink-logo.png` is the transparent 637 by 537 pixel logo.
Keep its proportions and clear space on every side; do not recolour it or place
text over it. At widths below about 120 pixels, use the text “iDink” in primary
blue because the logo detail is no longer legible.
