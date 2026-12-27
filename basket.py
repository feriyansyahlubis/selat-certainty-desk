"""Candidate basket for Selat Certainty Desk.

Selection logic (written from the bounty spec, 2026-12-27):
the score is annualized MPPM(gamma=10) over UTC calendar-day equity
splits, paid places need MPPM > 0, and gamma=10 punishes large daily
swings far more than it rewards raw profit.  The venue's prediction
universe is small (98 contracts); the only contracts that can pay
inside the race window are the ones ending 2026-12-29 / 2027-01-01,
and almost all of them are "a dramatic thing will not happen by
December 31" contracts whose favourite side already trades between
0.85 and 0.999.  So the strategy is a diversified carry basket:

* ultra tier (ask >= 0.995): events that are close to physically or
  institutionally impossible inside four days; sized largest because
  the tail probability is far below the price-implied one, carry is
  small but variance is near zero;
* high tier (0.985..0.995): very unlikely events, medium size;
* mid tier (0.85..0.985): unlikely-but-live events, small size, hard
  cluster caps because several contracts share one tail (a US move
  on Cuba flips five contracts at once; an Iran escalation flips
  four).

Every candidate carries a max_ask: if the market has already moved
past it, the carry left no longer pays for the tail and we skip.
Targets are notional dollars on a $100,000 paper account; total
deployment is ~15% of equity, so even a mid-tier flip is a ~0.2%
equity day, not a ruin day.
"""

# symbol, polymarket slug, outcome we buy, cluster, target $, max ask, tick
CANDIDATES = [
    # --- ultra tier: resolve 2027-01-01, ask ~0.996-0.999 ---
    ("WILL_JESUS_CHRIST_RETURN_BEFORE_2027_NO.POLYMARKET",
     "will-jesus-christ-return-before-2027", "No", "impossible", 1800, 0.999, 0.001),
    ("XI_JINPING_OUT_BEFORE_2027_NO.POLYMARKET",
     "xi-jinping-out-before-2027", "No", "leaders", 1500, 0.999, 0.001),
    ("TRUMP_OUT_AS_PRESIDENT_BEFORE_2027_NO.POLYMARKET",
     "trump-out-as-president-before-2027", "No", "leaders", 1500, 0.998, 0.001),
    ("PUTIN_OUT_BEFORE_2027_346_NO.POLYMARKET",
     "putin-out-before-2027-346", "No", "leaders", 1200, 0.998, 0.001),
    ("STRAIT_OF_HORMUZ_TRAFFIC_RETURNS_TO_NORMA_73F2E66E_NO.POLYMARKET",
     "strait-of-hormuz-traffic-returns-to-normal-by-december-31", "No", "iran", 1000, 0.998, 0.001),
    ("WILL_THE_IRANIAN_REGIME_FALL_BY_THE_END_OF_2026_NO.POLYMARKET",
     "will-the-iranian-regime-fall-by-the-end-of-2026", "No", "iran", 1000, 0.998, 0.001),
    ("JENSEN_HUANG_ANNOUNCED_RESIGNATION_OR_REM_0557755C_NO.POLYMARKET",
     "jensen-huang-announced-resignation-or-removal-again-by-december-31-2026", "No", "leaders", 800, 0.996, 0.001),
    ("WILL_THE_US_INVADE_IRAN_BEFORE_2027_NO.POLYMARKET",
     "will-the-us-invade-iran-before-2027", "No", "iran", 800, 0.996, 0.001),
    ("CLARITY_ACT_SIGNED_INTO_LAW_IN_2026_NO.POLYMARKET",
     "clarity-act-signed-into-law-in-2026", "No", "legislation", 800, 0.996, 0.001),
    ("WILL_VARIATIONAL_LAUNCH_A_TOKEN_BY_DECEMB_9D1915F1_NO.POLYMARKET",
     "will-variational-launch-a-token-by-december-31-2026-577-621", "No", "crypto", 600, 0.999, 0.001),
    # --- high tier: ask ~0.991-0.992 ---
    ("PETE_HEGSETH_OUT_AS_SECRETARY_OF_DEFENSE_729EE4F1_NO.POLYMARKET",
     "pete-hegseth-out-as-secretary-of-defense-by-december-31", "No", "leaders", 700, 0.992, 0.001),
    ("WILL_BITCOIN_DIP_TO_35000_BY_DECEMBER_31_E4B4F639_NO.POLYMARKET",
     "will-bitcoin-dip-to-35000-by-december-31-2026-744-877-748-219-467-465-646-211-122-947-537-552-555-361-972-954-635-887-657-996-643", "No", "crypto", 700, 0.992, 0.001),
    ("RUSSIA_X_UKRAINE_CEASEFIRE_BY_DECEMBER_31_2026_NO.POLYMARKET",
     "russia-x-ukraine-ceasefire-by-december-31-2026", "No", "ukraine", 500, 0.992, 0.001),
    # --- mid tier: live tails, small size, cluster-capped ---
    ("CUBAN_REGIME_FALLS_IN_2026_NO.POLYMARKET",
     "cuban-regime-falls-in-2026", "No", "cuba", 300, 0.975, 0.001),
    ("CUBA_LEADER_MIGUEL_DIAZ_CANEL_IN_US_CUSTO_C97F6E2D_NO.POLYMARKET",
     "cuba-leader-miguel-diaz-canel-in-us-custody-by-december-31", "No", "cuba", 200, 0.958, 0.001),
    ("WILL_THE_US_INVADE_CUBA_IN_2026_NO.POLYMARKET",
     "will-the-us-invade-cuba-in-2026", "No", "cuba", 150, 0.947, 0.001),
    ("MIGUEL_DAZ_CANEL_OUT_AS_LEADER_OF_CUBA_BY_ACF2C3B8_NO.POLYMARKET",
     "miguel-daz-canel-out-as-leader-of-cuba-by-december-31-113-682", "No", "cuba", 150, 0.923, 0.001),
    ("US_STRIKE_ON_CUBA_BY_DECEMBER_31_NO.POLYMARKET",
     "us-strike-on-cuba-by-december-31", "No", "cuba", 80, 0.855, 0.001),
    ("ISRAEL_X_IRAN_CEASEFIRE_CONTINUES_THROUG_839407D2_YES.POLYMARKET",
     "israel-x-iran-ceasefire-continues-through-december-28", "Yes", "iran", 300, 0.978, 0.001),
    ("ISRAEL_X_IRAN_CEASEFIRE_CONTINUES_THROUG_4D0D0E11_YES.POLYMARKET",
     "israel-x-iran-ceasefire-continues-through-december-31-415", "Yes", "iran", 200, 0.923, 0.01),
    ("WILL_OPENAI_HAVE_THE_BEST_AI_MODEL_AT_TH_E286135C_YES.POLYMARKET",
     "will-openai-have-the-best-ai-model-at-the-end-of-december-2026", "Yes", "ai", 150, 0.914, 0.001),
    ("WILL_GOOGLE_HAVE_THE_BEST_AI_MODEL_AT_THE_16E6F9F5_NO.POLYMARKET",
     "will-google-have-the-best-ai-model-at-the-end-of-december-2026", "No", "ai", 120, 0.931, 0.001),
    ("WILL_AI_CHIP_EXPORT_LICENSING_BECOME_LAW_THIS_YEAR_NO.POLYMARKET",
     "will-ai-chip-export-licensing-become-law-this-year", "No", "legislation", 120, 0.892, 0.001),
]

# Second basket, only after the 2027-01-01 resolutions land: far-dated
# near-certain contracts whose mark should drift toward 1 into the
# 2027-01-02 deadline.  Small, because the drift in one day is tiny
# and we would rather bank the resolution carry than chase marks.
LATE_CANDIDATES = [
    ("WILL_THE_FED_DECREASE_INTEREST_RATES_BY_2_23A2493F_NO.POLYMARKET",
     "will-the-fed-decrease-interest-rates-by-25-bps-after-the-january-2027-meeting-20260729233815504",
     "No", "fed", 1500, 0.997, 0.001),
    ("WILL_AVENGERS_DOOMSDAY_BE_THE_TOP_GROSSIN_B4292221_NO.POLYMARKET",
     "will-avengers-doomsday-be-the-top-grossing-movie-of-2026", "No", "movie", 800, 0.996, 0.001),
    ("WILL_MANCHESTER_UNITED_WIN_THE_2026_27_EN_37E346E2_NO.POLYMARKET",
     "will-manchester-united-win-the-2026-27-english-premier-league-epl-championship-20260701200428762",
     "No", "sport", 800, 0.999, 0.001),
]

CLUSTER_CAPS = {          # max notional $ per shared-tail cluster
    "cuba": 900,
    "iran": 3400,
    "leaders": 6000,
    "ai": 300,
    "legislation": 1000,
    "crypto": 1500,
}
MAX_DEPLOYED = 16000      # hard ceiling on basket notional ($)
MIN_ASK = 0.80            # below this the contract is not near-certain
MAX_SPREAD = 0.03
