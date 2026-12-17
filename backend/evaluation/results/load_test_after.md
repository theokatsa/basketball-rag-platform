# Load test: scouts at once (evaluation/load_test.py, 2026-12-17 17:09)

One server process (uvicorn, one worker) without a language model; Supabase free plan over the network; client on the same laptop (8 cores / 16 threads, 7.3 GB RAM). Think time 1.0 s on average; 60 s measured per level after 10 s warm-up.

| Scouts at once | Pages/s | Requests/s | Page p50 ms | Page p95 ms | Request p50 ms | Request p95 ms | Errors | Cache hits | Server CPU (cores) | Server MB |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 0.3 | 1.06 | 1744 | 4493 | 728 | 4431 | 0 (0.0%) | 3% | 0.22 | 687 |
| 5 | 1.84 | 6.31 | 1037 | 6746 | 500 | 3891 | 0 (0.0%) | 39% | 0.67 | 703 |
| 10 | 2.83 | 9.79 | 186 | 7394 | 163 | 3316 | 0 (0.0%) | 79% | 1.16 | 592 |
| 25 | 5.06 | 16.54 | 1461 | 15689 | 1177 | 12183 | 0 (0.0%) | 80% | 3.9 | 630 |
| 50 | 5.07 | 16.47 | 6596 | 18161 | 4802 | 13750 | 0 (0.0%) | 87% | 4.59 | 663 |
| 100 | 5.86 | 21.4 | 13193 | 26557 | 7999 | 22008 | 5 (0.4%) | 90% | 2.83 | 686 |

Page times by kind of page (p50 / p95 ms):

| Scouts | home | top | player | team | game | chat |
|---|---|---|---|---|---|---|
| 1 | 14 / 2591 | - | 2218 / 4493 | 412 / 591 | 4355 / 7013 | 1475 / 2564 |
| 5 | 14 / 193 | 27 / 127 | 1714 / 5948 | 483 / 1047 | 6690 / 10432 | 1814 / 3126 |
| 10 | 22 / 595 | 36 / 952 | 190 / 24117 | 59 / 824 | 98 / 15892 | 2424 / 7192 |
| 25 | 1110 / 2043 | 932 / 2988 | 1478 / 18546 | 1153 / 4197 | 1341 / 28194 | 9318 / 15633 |
| 50 | 5443 / 8912 | 4210 / 12028 | 7446 / 18759 | 5511 / 9496 | 5594 / 20744 | 12702 / 19859 |
| 100 | 8431 / 24076 | 11473 / 25866 | 16678 / 36142 | 10958 / 20028 | 14420 / 25506 | 11716 / 25836 |

Failed requests by status: 100 scouts: {'ReadError': 1, 'RemoteProtocolError': 4}
