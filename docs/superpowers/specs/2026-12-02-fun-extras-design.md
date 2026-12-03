# Fun extras: league map, trade card, Abe's one-liners — short design

Date: 2026-12-02. Owner approved in chat ("Build it").

## Why
Make Abe more fun and more useful in negotiations: see which teams are
buyers or sellers, share a deal in the league chat with proof it's fair, and
give Abe a voice.

## What
1. **League map** (tab beside the player board): one dot per team, x = total
   dynasty value (players + picks), y = title odds (offseason: starters'
   points per game, labelled). Dashed lines at the league medians split four
   groups: Contenders (high/high), All-in (high now, low value), Rebuilders
   (high value, low now), Stuck in the middle (low/low). Owner highlighted;
   clicking a team sets it as trade partner.
2. **Trade card**: "Share card" in the trade panel draws a PNG (canvas): both
   sides with headshots and values, the fairness bar, Abe's verdict and
   one-liner, and an "Abe-approved · fair deal" stamp when values are within
   10%. Copy to clipboard or download. No league name on it. Headshots go
   through a same-origin proxy (`/api/headshot/{id}`, in-memory cache)
   because Sleeper's CDN sends no CORS headers.
3. **One-liners**: an original, Lincoln-flavoured line under each
   recommendation, chosen from a per-verdict pool (plus a "many picks" pool
   when the owner gives 3+ picks). Same trade → same line (hash of asset ids).

## Calls made by Claude
- Quadrant split at medians; ties count as "high".
- Headshot proxy accepts numeric Sleeper ids only.
- The stamp follows fairness only, not the verdict.

## Non-goals
Posting to Sleeper (API is read-only); trade partner finder; comparison view.
