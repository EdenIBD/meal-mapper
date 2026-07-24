# Inside the Evidence — immersive design system

## Experience

Inside the Evidence is a scroll-driven journey through a contemporary culinary
research house. Ten bespoke, photoreal editorial scenes provide the actual
world rather than acting as mood-board references. The spatial clarity,
changing scale and sparse corner interface are informed by high-end
experimental sites without copying their assets or monochrome worlds.

The presentation is not ten slides and not one kitchen with ten overlays. The
visitor moves through ten materially different spaces:

1. kitchen atrium;
2. claim shell;
3. evidence chamber;
4. pantry discovery aisle;
5. query passage;
6. bounded tool room;
7. recipe studio;
8. local snapshot archive;
9. listening alcove;
10. proof table.

One saffron evidence thread connects every threshold. `Product → Fact → Source
→ Time` remains the anatomy of evidence, not the chapter structure.

The complete storyboard is
`docs/design/foodgraph-igloo-redesign/STORYBOARD.md`; the coordinated journey
map is `docs/design/foodgraph-igloo-redesign/storyboard/00-immersive-journey-map.png`.

## Palette

| Role | Token | Value | Use |
| --- | --- | ---: | --- |
| Canvas | `--canvas` | `#F1EEE6` | warm daylight world |
| Canvas soft | `--canvas-soft` | `#F7F5EF` | quiet inspected surfaces |
| Surface | `--surface` | `#FFFEFA` | controls and panels |
| Ink | `--ink` | `#171915` | primary text |
| Ink secondary | `--ink-secondary` | `#565C55` | body copy |
| Rule | `--rule` | `#CFD3CA` | structure |
| Product / signal | `--product` | `#FFB000` | selected product and path |
| Fact | `--fact` | `#D86135` | captured fact |
| Source | `--source` | `#B58A45` | provenance |
| Time | `--time` | `#7E9F6F` | capture time |
| Recipe | `--recipe` | `#6387A2` | recipe relationship |
| Ingredient | `--ingredient` | `#6D8BA2` | ingredient relationship |
| Validated | `--validated` | `#6F9463` | passed state |

Semantic colours are material inlays and path signals. They do not flood the
canvas or create a rainbow dashboard. Shape, label and position remain
non-colour cues.

## Typography and UI

- Manrope Variable for editorial display copy.
- IBM Plex Mono for chapters, runtime state, controls, code and metadata.
- Both are bundled locally.
- Display copy is large and low-density; supporting data remains compact.
- The brand and runtime state stay in the upper corners.
- The complete ten-step rail stays on the right on desktop and becomes a thin
  strip above the controls on mobile.
- Inspector, Query, Trace, Notes and Fullscreen remain secondary controls.
- Cards are used only where a real control or inspected data surface requires a
  boundary.

## Motion

- Chapter sections are long scroll ranges; the renderer stays fixed.
- Scroll progress crossfades adjacent full-bleed scene plates while applying a
  restrained opposing pan and push-in, producing depth without fake geometry.
- Copy fades before the visual threshold and returns near the next
  resting frame.
- Every chapter has a stable URL-addressable frame.
- The active mechanism has narrative meaning: broken bridge, opening rings,
  selected pantry product, validation frames, tool presses, recipe paths,
  offline window, waveform or final certificate.
- No perpetual particle field or idle animation loop.
- Reduced motion jumps to the exact chapter frame and removes smooth scrolling.

## Responsive contract

- Desktop gives the cinematic space the majority of the viewport and positions copy
  according to each room.
- Mobile preserves the scene in the upper half and uses a compact,
  scrollable editorial surface in the lower half.
- The ten steps and Evidence control remain reachable on narrow screens.
- 2D, static and semantic text views keep all evidence available when the
  cinematic layer is deliberately disabled.

## Quality bar

- Warm food-aware materiality, not ice, black-mode futurism or generic AI
  gradients.
- One purposeful hero object or architectural mechanism per resting frame.
- Sparse interface chrome.
- No external runtime image, font or model dependency.
- Every generated scene is committed locally in `presentation/public/scenes/`.
- All claims, queries, safety boundaries and controls remain semantic HTML.
