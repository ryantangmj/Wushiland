# Wushiland visual guide

DRAFT, built from client screenshots on Oct 31, 2026. Colors are eyeballed from screenshots (approximate). Replace with the HQ brand kit when available.

Purpose: describe how Wushiland graphics look so the tool can write image prompts for CONCEPT sketches that give store staff inspiration. Concepts are never final art and are never posted as generated.

## 1. Rules for any generated concept

- **Label.** Every output is a concept for inspiration only. Staff recreate approved versions in Canva or with HQ.
- **No text by default.** Image models misspell words and invent details. Leave clear space for the headline, offer and fine print; staff add the real text later. Only include text if the exact strings are supplied.
- **No logo.** Never draw or imitate the logo. Leave a clear zone for it. Show plain, unprinted clear cups.
- **No offers unless on file.** Never show a price, discount, date or offer unless an active offer in offers.json or the user supplied the terms.
- **Menu.** HQ's graphics name only two drinks: "Green Tea Latte / Matcha Foam" and "Matcha Latte". Do not name other drinks. Describe drinks by look (colors, layers) unless the menu is provided.
- **Claims.** HQ's tagline 本場日本の抹茶 ("authentic Japanese matcha") is HQ-approved wording. Do not write similar origin or quality claims (ceremonial grade, organic, healthy).
- **No** people, faces, hands, competitor brands, copyrighted characters or third-party logos.
- **Resemble, don't copy.** Keep the style, but change the composition, props and wording compared with HQ's images.

## 2. Recurring brand elements

- **Logo:** black engraved line art of a flying fish carrying a boba cup, with the wordmark "WUSHILAND BOBA" beneath (the "O" in BOBA is a boba pearl). Placement on HQ graphics: top-right corner or bottom-center. Printed in black on the cups. On Instagram the avatar is the same logo on a yellow circle.
- **Divider:** thin horizontal line with a small four-point star in the middle (HQ style).
- **Japanese tagline:** small, light type above the headline on the HQ matcha set.
- **Signature color:** Wushiland Yellow, Pantone 102c, #FCE300 (official, must stay consistent). Wushiland Black is #000000. Tints of each at 80/60/40/20% are approved.
- **Pearl icon:** a hand-drawn ring around a glossy boba pearl, also used as the O in BOBA.
- **Logo rules:** never twist, rotate, recolor, stretch or add a shadow, and keep it visible. Approved versions: black on white, yellow or wood; white with a yellow pearl on dark. Code places the real logo file after the image is made, so the model must only leave the space empty.

## 3. Style A: HQ "zen minimal" (Matcha Series relaunch, Oct 2026)

Reference files: hq_matcha_*.jpg

- **Background:** seamless studio backdrop in soft warm off-white to pale grey (about #F3F1EA). Soft natural window light, gentle shadows.
- **Headline:** large high-contrast serif in capitals, with a gradient from deep green (about #1F3D2B) through olive (#7A8F1E) to gold (#E3C000). Supporting text in the same serif family; small caps for labels.
- **Props:** beige stone pedestals and rounded stone discs, green moss, driftwood branches, pale green jade stones, a bamboo whisk (chasen) on a slate tile, matcha powder, loose tea leaves in a small leaf-shaped dish, raked sand garden.
- **Drinks:** tall clear cups with clean, visible layers: green foam over amber tea over white milk; vivid green blending into white milk; amber or orange fruit tea with a green foam cap; a cream-colored drink with green foam.
- **Composition, landscape 16:9:** headline top-left, drinks in a row across the lower half at different heights on pedestals, props in the corners, logo top-right.
- **Composition, portrait 9:16:** headline in the top third, divider, two cups center on pedestals, sand garden in the foreground, logo bottom-center.
- **Mood:** calm, premium, Japanese-inspired minimalism.
- **Offer block (only when an offer is active):** below the headline, a small-caps label between thin rules, one or two lines of offer text in the serif, then the date range.

## 4. Style B: Pittsburgh bold promo (yellow)

Reference: the Dec 2025 Happy Hour post and the cherry-blossom post in ig_screenshot_*.jpg

- **Background:** flat saturated yellow (about #FFD60A).
- **Type:** huge bold sans in white and dark red-brown; italic condensed display type for badges ("HAPPY HOUR"); big words rotated along an edge ("BUY TWO" runs vertically on the left).
- **Badge:** dark red-brown rounded rectangle with white text for the time window.
- **Products:** glossy photos of cups with toppings, overlapping on the right side.
- **Fine print:** small block under the main offer.
- **Seasonal decoration:** for example cherry-blossom branches, black line-art cup illustration.
- **Mood:** loud, friendly, high energy, student-focused.

## 5. Style C: dark premium

Reference: the Feb 2026 matcha BOGO and the Jun 2025 Roasted Oolong posts in ig_screenshot_*.jpg

- **Background:** dark wood table with a slate tile, or a misty tea-plantation hillside photo with a dark green tint.
- **Type:** cream or gold serif, italic script for the product name; a gold-outlined box with small-caps label ("ONE DAY ONLY", "LIMITED TIME ONLY"); gold hairline underline.
- **Props:** bamboo whisk, small matcha bowl, matcha powder in a dish, tea leaves.
- **Fine print:** very small block in a lower corner.
- **Mood:** crafted, premium, origin story.

## 6. Offer and fine-print conventions (from past posts)

- Date formats vary: "12.01.2025 - 12.12.2025", "MON 06/02 → 07/06 SUN", "30 October 2026 - 01 November 2026". Use the format in the offer record.
- Past posts carried fine print such as: where valid ("Valid only at Pittsburgh", "Available at all locations, in-store only"), "cannot be combined with other promotions", "while supplies last", "toppings not included", "lowest-priced drink will be free".
- State only fine print that appears in the offer record. Otherwise flag "HQ must supply fine print".

## 7. Formats

- 16:9 landscape (HQ hero images, feed) and 9:16 portrait (stories). Instagram crops feed images.
- Concept defaults: portrait for story-style posts, landscape for feed posts.

## 8. Image prompt template

```
Concept image for staff inspiration (not final art).
Style: <plain-words description of style A, B or C from sections 3-5>
Format: <portrait 9:16 | landscape 16:9 | square>
Scene: <what the post is about, in visual terms>
Drinks: <describe by color and layers; plain clear cups with no printing>
Props and setting: <from the style's prop list>
Composition: <where the drinks sit; which area is left empty for headline and offer text>
Lighting and mood: <from the style>
Constraints: no text, no letters, no numbers, no logos, no people, no hands, no competitor brands, no watermarks.
```

Seasonal hook: only when the context card says hot-drink season (mid-Nov to end of Feb), show warm drinks with a hint of steam and cozy light, in the same palette.

## 9. Style D: bright product photo (client photography, 2026)

Reference files: data/assets/references/photo_*.jpg

- **Background:** one simple set per shoot: sky and hanging white linen, soft pastel corner, warm plain wall.
- **Drinks:** three or four cups in a row at slightly different depths, with bright, clean color.
- **Props:** the drink's own ingredients, such as cut citrus, cones, brown sugar or tea leaves.
- **Light:** soft natural daylight with long gentle shadows.
- **Mood:** fresh, cheerful, product first.

## 10. Style E: campus spirit (optional, for CMU and Pitt moments)

- **Colors only.** Pitt: royal blue and gold. CMU: deep red, iron gray and a plaid tartan pattern.
- **Never** use university logos, mascots, seals or wordmarks. They are licensed and need the school's permission.
- **Mood:** proud, game-day energy, with drinks as the hero.
