# DEMO MODE (canned answer, no model call)

- Model: none (demo mode answers are canned)
- Recorded: 2026-11-17T19:58:18-05:00 · app date: 2026-11-17 · commit `6485c92`
- Prompt: "Plan the week of Dec 8 (finals week). What events are on that week? Then run a brand check on your promo caption."

## Tool calls (scripted by demo mode, not chosen by a model)

| # | Tool | Arguments | Result |
|---|---|---|---|
| 1 | `get_week_context` | `{"start_date": "2026-12-08"}` | [{"date": "2026-12-08", "weekday": "Tuesday", "school_status": {"cmu": "finals", "pitt": "finals"}, "mode": "finals", "season": "winter", "hot_drink_flag": true, "weather_class": "winter", "events": [], "event_dip_flag": false, "catering_flag": false, "rules_triggered": ["hot_drink_season", "weather … (4682 more characters in the .json file) |
| 2 | `get_offers` | `{"date": "2026-12-08"}` | {"date": "2026-12-08", "active": [{"id": "keychain_10_off_2027_02", "name": "Wushiland keychain: 10% off drinks", "type": "percent_off", "start": "2026-11-04", "end": "2027-02-28", "items": "entire drink order", "mechanic": "Flash your Wushiland Boba keychain and get 10% off your entire drink order" … (2850 more characters in the .json file) |

## Final answer (shown to the user)

WEEK OF Tue Dec 8, 2026  |  Mode: finals
Key flags: finals period at CMU and Pitt (exact exam days vary by course); hot drinks [rule: hot_drink_season]; winter weather class (assumption) [rule: weather_winter]; no events on file

| Day | Channel | Post idea | Why (rules) |
|---|---|---|---|
| Tue 12/8 | Instagram | "Finals fuel" - hot milk tea next to a stack of notes | Finals mode; [rule: hot_drink_season] |
| Wed 12/9 | Story only | "Study spot check-in": shop seating and hours (non-promo) | Non-promo mix to reduce fatigue |
| Thu 12/10 | Email | "You've got this" finals email featuring hot drinks | [rule: hot_drink_season] |
| Fri 12/11 | Instagram | Warm drink close-up, cozy winter mood (resemble HQ style) | [rule: weather_winter] (assumption) |
| Sat 12/12 | Story only | Encouragement poll: "How many finals left?" | Engagement, non-promo |
| Sun 12/13 | No post | Rest day | Fatigue limit |
| Mon 12/14 | Instagram | "Last stretch" post + reminder that winter break hours are coming (if hours change) | Break per the calendar [rule: offseason_gap] |

**Email idea:** Subjects: "Finals week? We've got your hot tea" / "A warm break from studying". Send time: test 11 AM vs 8 PM - no data yet.
**Promo idea:** None on file. A finals offer would need its terms supplied [rule: offer_must_be_on_file].
**Draft copy:**
1. "Finals week mode: on. Grab a hot milk tea and keep going 📚"
   Why this works: Matches the student mood during finals and keeps the voice casual.
2. "Need a break from the library? Our seats (and our hot drinks) are here."
   Why this works: Positions the shop as a study break without any offer.
3. "Almost there. Treat yourself to something warm."
   Why this works: Encouraging, brief, and features a hot drink.

**HQ approval:**
- All captions and the finals email
- Any change to holiday or break hours
**Assumptions to confirm:**
- Finals dates are approximate in the calendar (approximate = true) - confirm exam days
- Posting volume (3-5 feed posts or emails a week) is a general guideline from public advice, not client data
- weather_class "winter" is an assumption based on month

---
*Demo mode: canned example answer. Context cards in the panel below are real.*
