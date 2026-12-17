# Load test, step 1 (cache, compressed on every hit): scouts at once (evaluation/load_test.py, 2026-12-17 17:00)

One server process (uvicorn, one worker) without a language model; Supabase free plan over the network; client on the same laptop (8 cores / 16 threads, 7.3 GB RAM). Think time 1.0 s on average; 60 s measured per level after 10 s warm-up.

| Scouts at once | Pages/s | Requests/s | Page p50 ms | Page p95 ms | Request p50 ms | Request p95 ms | Errors | Cache hits | Server CPU (cores) | Server MB |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 0.36 | 1.42 | 875 | 5397 | 485 | 4229 | 0 (0.0%) | 9% | 0.14 | 684 |
| 5 | 1.52 | 5.23 | 677 | 7766 | 377 | 5045 | 0 (0.0%) | 46% | 0.77 | 671 |
| 10 | 2.92 | 9.6 | 450 | 12123 | 329 | 4862 | 0 (0.0%) | 75% | 1.27 | 621 |
| 25 | 4.42 | 14.15 | 1621 | 14801 | 1120 | 11183 | 0 (0.0%) | 80% | 1.82 | 653 |
| 50 | 6.47 | 20.74 | 5400 | 21554 | 3647 | 12258 | 0 (0.0%) | 86% | 3.31 | 676 |
| 100 | 5.76 | 20.69 | 14079 | 30541 | 9088 | 23478 | 2 (0.2%) | 89% | 1.86 | 692 |

Page times by kind of page (p50 / p95 ms):

| Scouts | home | top | player | team | game | chat |
|---|---|---|---|---|---|---|
| 1 | 29 / 29 | 88 / 94 | 989 / 4232 | 450 / 520 | 5397 / 12847 | 1635 / 1708 |
| 5 | 113 / 220 | 104 / 369 | 916 / 10506 | 500 / 766 | 1371 / 9987 | 1625 / 4831 |
| 10 | 205 / 1140 | 217 / 914 | 544 / 20763 | 97 / 1978 | 1730 / 13635 | 2292 / 4646 |
| 25 | 928 / 3828 | 758 / 2224 | 1646 / 14230 | 1109 / 6415 | 1971 / 28652 | 7891 / 12921 |
| 50 | 3572 / 7331 | 4051 / 7741 | 5780 / 26915 | 4525 / 8993 | 5861 / 17816 | 12276 / 24654 |
| 100 | 11357 / 23646 | 11212 / 23532 | 19181 / 32922 | 10117 / 31505 | 14079 / 20997 | 12255 / 25449 |

Failed requests by status: 100 scouts: {'RemoteProtocolError': 2}
