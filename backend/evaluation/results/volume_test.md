# Volume test: more scouts' data (evaluation/volume_test.py, 2026-12-17 17:13)

Simulated scouts copied from today's 599 (each copy: one scout's views, moved by up to 20 days); measured on Supabase (free plan) over the network, without the site's caches; median of 7 runs. Removed afterwards: the counts are back to 600 scouts and 14,438 views.

| Scouts | Views | player_views MB | Database MB | most viewed (30 days) | most viewed (ever) | trending | users also viewed (a popular player) | a scout's own activity | record one view |
|---|---|---|---|---|---|---|---|---|---|
| 600 | 14,438 | 4.41 | 432.2 | 158.2 | 72.7 | 76.0 | 90.5 | 244.5 | 294.1 |
| 1,798 | 42,784 | 7.34 | 435.3 | 180.1 | 98.3 | 89.8 | 130.9 | 267.4 | 293.4 |
| 3,595 | 86,944 | 13.47 | 441.8 | 241.2 | 132.3 | 109.5 | 199.7 | 278.2 | 292.7 |

Per scout: about 3.1 KB of views (24 views each).
