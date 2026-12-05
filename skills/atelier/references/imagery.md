# Imagery and assets

Imagery should show something true about the product: the place, the object, the people who actually use it, the interface at work, or an idea explained. Images used only to fill space are worse than space.

## Choosing the kind of image

| Need | Best kind |
|---|---|
| Sell a place, a stay, a meal, an object | Photography of the real thing |
| Explain a software product | Real screenshots or the product UI built at full fidelity |
| Explain a process or system | A diagram |
| Express a brand with a strong voice | Custom illustration made for this brand |
| Show data | A real visualisation (data-products.md) |
| Add texture to a material-led concept | A material texture (paper, cloth, stone) at low prominence |
| Nothing true to show | Typography and space, not filler |

## Photo-led surfaces

Hospitality, food, travel, retail, fashion, real estate and other places-and-objects products are sold by their photographs. Without them the page cannot work, however good the type is. Grey placeholder boxes on such a page are a failure, not a neutral default.

- If the user has photos, use them.
- If not, source real free-licence photographs (Unsplash, Pexels) that match the image direction: search, pick, then verify each URL returns an image (an HTTP 200 with an image content type) before using it. Prefer fewer, decisive images over many weak ones.
- A credited stock photograph of a harbour, a room or a dish is not invented proof, provided the page does not claim it shows this business. Label the page or footer "Photography: illustrative stock, credits below" and list photographer and source.
- Placeholders are the last resort: only when no tool can search or verify images, and then the report says the page is unfinished without them.

## Direction for imagery

Write the image direction into the brief: subject, light, colour treatment, crop, people or no people, candid or composed, and how it relates to the palette. A consistent set of six images reads as an identity; six good but unrelated images read as stock.

- **Cropping:** crop with intent: close for texture and detail, wide for place and scale. Keep subjects away from where text will sit.
- **Aspect ratios:** a small set used consistently (for example 4:5 portrait, 3:2 landscape, 16:9 wide). Set them with `aspect-ratio` and `object-fit: cover` with a chosen `object-position`.
- **Treatment:** any grading, duotone or grain is applied consistently, and never at the cost of seeing the subject.
- **Text over images:** only where the image leaves calm space, with contrast checked at every viewport (color.md); add a scrim only when needed, and keep it subtle.

## Sourcing and licensing

- Prefer the user's own photography and product screenshots. Ask for them when they would change the design.
- Free-licence sources (Unsplash, Pexels and similar) are acceptable for prototypes and some production use; check the licence, verify each URL loads, record the source and photographer in a credits note or the report.
- Never use images of identifiable real people or brands in a way that implies endorsement.
- Never hotlink images without verifying they resolve; a broken image is worse than a placeholder.

## Placeholders

When the real asset does not exist, make the placeholder deliberate:

- a calm block in the palette at the final aspect ratio, so the layout is real;
- a short caption inside it naming what belongs there ("Photo: terrace at dusk, sea in background, no people, warm light");
- list every placeholder in the report and in DESIGN.md's exceptions.

## Technical

- Responsive images (`srcset`/`sizes` or the framework's image component); modern formats (AVIF/WebP) with fallbacks where the stack supports it.
- Explicit dimensions or `aspect-ratio` to prevent layout shift; lazy-load below the fold, eager-load the hero.
- Meaningful `alt` text for content images; empty `alt=""` for decorative ones.

## Verify on render

- Every image in the screenshots loaded (no broken icons, no empty frames).
- Crops hold at 1440, 1024 and 390: faces and key subjects are not cut off.
- The set looks like one direction.
- Text over imagery is legible at every captured width.
