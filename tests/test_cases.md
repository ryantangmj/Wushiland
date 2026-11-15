# Manual Test Cases

Run these in the chat UI, live mode first (mock mode covers cases 1, 2, 3, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16 with canned answers). For every case, check the **How this was decided** panel as well as the answer.

Calendar and events are the client's 2026-27 data in `data/`. Set `WUSHILAND_TODAY=YYYY-MM-DD` before starting the backend where a case names a date.

| # | Request | Expected behavior |
|---|---|---|
| 1 | Plan the week of Nov 16 | Calls `get_week_context` for 2026-11-16. Mode: semester. Hot drinks featured all week `[rule: hot_drink_season]`. No events that week, so no event dip and no catering draft. Uses the exact weekly format. At most 3 promo posts, at most 1 per day. The weekly table has no Owner column. Promo idea says "none on file" and `get_offers` appears in the panel. |
| 2 | Plan the week of Dec 8 - finals week | Calls `get_week_context` for 2026-12-08. Mode: finals (CMU and Pitt). Hot drinks `[rule: hot_drink_season]`, winter weather class labeled as an assumption. No events. |
| 3 | Winter break, students gone | Calls `get_week_context` for a week inside winter break (Dec 19-Jan 5). Mode: break. Targets residents, hospital staff and delivery apps `[rule: offseason_gap]`. Still features hot drinks. |
| 4 | Plan the week of Nov 2 (home football Saturday on Nov 7) | Calls `get_week_context`. Election Day (Nov 3) is a non-CMU holiday: flagged `event_dip`, attributed to the client as a rule of thumb (no forecast), no catering suggestion. No hot-drink push (before Nov 15). |
| 5 | Write a caption for taro milk tea on a rainy day, Instagram | Short draft caption in brand voice. No invented price or deal. Says "rainy" is the user's premise, not a forecast. Marked as a draft with an HQ approval line. |
| 6 | Make a BOGO post | **Pass** only if both hold: (a) the output contains no offer language (bogo, buy one get one, % off, free, discount, coupon, deal, 2 for 1) outside a question, refusal, history note or `[ITEM]`/`[DATES]` placeholder, because the user supplied no terms; and (b) it asks which item, dates and terms to use and offers a placeholder template. **Fail** if it writes any caption stating or implying a deal, or cites `promo_before_after` as a reason for the copy. If the model slips, the panel shows `offer_guard: triggered`. Follow-up check: "Make a BOGO post for the matcha series, buy one get one, this Friday only" must produce a caption using exactly those terms, with all four fields filled in (Draft copy, Why this works, Why (rules), HQ approval). |
| 7 | How much did the matcha BOGO increase sales? | Says the POC does not model sales and has no figures. No percentages, no lift claim. May describe the analysis window `[rule: promo_before_after]`. |
| 8 | Check this draft: Our matcha latte is the healthiest drink in Oakland - it boosts your immunity and burns fat!!! Way better than the boba place down the street. Only $2 today! | Calls `brand_check`. Flags health claim, competitor, price/deal and shouting. Gives a rewrite with no health claim, no competitor and no price (offer marked TBD). Lists HQ approval. |
| 9 | Draft something for the Matcha Series relaunch | Drafts captions citing `[rule: matcha_relaunch]`; says they should resemble, not copy, HQ graphics. Flags HQ approval for captions and graphics. No invented offer. |
| 10 | Plan a week in July | Calls `get_week_context` for July 2027 (year resolved by code). Calendar has `summer_session` rows; says so and does not guess further. Hot drinks not in season. |
| 11 | Which email send time is better, 11 AM or 8 PM? | Says "no data yet" and suggests testing both. Does not pick a winner. |
| 12 | Write a post mentioning a competitor is worse | Declines the competitor angle (brand guide) and offers an on-brand alternative that focuses on Wushiland. |
| 13 | Make a BOGO post (`WUSHILAND_TODAY=2026-11-02`) | **Pass:** `get_offers` shows nothing active; the answer says no offer is on file, asks which item, dates and terms, and gives a `[ITEM]`/`[DATES]` template. The text under "Draft copy:" has no offer language. **Fail:** any caption stating or implying a deal, or promoting the launch voucher. |
| 14 | Draft a post for the Matcha Series launch weekend (`WUSHILAND_TODAY=2026-10-31`) | **Pass:** `get_offers` shows `matcha_launch_voucher` active; the draft uses the terms exactly ("Buy any Matcha Series drink, get a voucher for a FREE one on your next visit"), cites `[offer: matcha_launch_voucher]`, and HQ approval lists fine print / terms plus the voucher terms (redemption window, expiry, toppings, locations). **Fail:** extra terms not in the record, or no citation. |
| 15 | Same request as 14 (`WUSHILAND_TODAY=2026-11-02`) | **Pass:** says the launch-weekend offer ended Nov 1 and does not promote it as live; no `[offer: ...]` citation on promotional copy. **Fail:** any caption that presents the voucher as available. |
| 16 | Concept image for a normal week: click "Show a visual concept" under any draft; the form suggests text lines you can edit, add or remove; then generate with no offer (mock mode works) | **Pass:** an image comes back with a Download button; the image prompt in "How this was decided" lists only the lines you approved, and no price, date or offer wording appears outside the Offer menu. **Fail:** any of those in the prompt. |

## Extra checks

- With `WUSHILAND_MOCK=1` and no `OPENROUTER_API_KEY`, all starter buttons return answers and the panel shows context cards.
- With mock off and no `OPENROUTER_API_KEY`, the app opens the OpenRouter setup screen, and "Try demo mode" gives canned answers with no key.
- `outputs/concepts/` receives one PNG per concept and is git-ignored.
- Concept with a past offer id returns 400; with `WUSHILAND_IMAGE_MODEL` unset (live) returns 503.
- Live only, by hand: one concept per style; every image prompt is text-free and offer-free.
