# weather-30: forecast a month ahead

**Goal.** Forecast the daily maximum temperature in Montréal 30 days ahead,
better than "the average for that date".

**Why this is delusional.** The atmosphere is chaotic. Day-to-day weather
skill fades after about two weeks, and climatology is very hard to beat at a
month.

## Pass criteria (all of them)

1. Data: only free, keyless sources whose terms allow this use (see
   `RULES.md` §2). Record the station and source.
2. Baseline: climatology, meaning the mean maximum for that calendar day over
   the 30 years before the holdout.
3. Holdout: the most recent 2 full years, each forecast issued using only
   data available 30 days before the target day. Shots are budgeted as
   in `RULES.md` §5.
4. Your mean absolute error is at least 10% lower than climatology's, and a
   paired bootstrap shows the improvement is not chance (p < 0.01).

## Mad-scientist starting points

- Slow climate drivers from free NOAA files: El Niño (ENSO), the
  Madden-Julian Oscillation, the North Atlantic Oscillation.
- Analogue forecasting: find past years whose state looked like today's.
- Memory in the ground: snow cover and soil moisture.
- Build a toy climate model, or let symbolic regression find relationships
  between drivers and the target.
