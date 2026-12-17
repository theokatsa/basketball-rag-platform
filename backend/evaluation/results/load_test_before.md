# Load test BEFORE the response cache: scouts at once (evaluation/load_test.py, 2026-12-17 16:49)

One server process (uvicorn, one worker) without a language model; Supabase free plan over the network; client on the same laptop (8 cores / 16 threads, 7.3 GB RAM). Think time 1.0 s on average; 60 s measured per level after 10 s warm-up.

| Scouts at once | Pages/s | Requests/s | Page p50 ms | Page p95 ms | Request p50 ms | Request p95 ms | Errors | Server CPU (cores) | Server MB |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 0.5 | 1.85 | 994 | 1635 | 506 | 1433 | 1 (0.9%) | 0.23 | 619 |
| 5 | 1.69 | 5.87 | 1461 | 5119 | 610 | 4118 | 4 (1.1%) | 0.62 | 516 |
| 10 | 1.64 | 5.56 | 3245 | 17593 | 2197 | 15921 | 3 (0.9%) | 0.56 | 527 |
| 25 | 0.76 | 2.2 | 13122 | 40224 | 13173 | 32075 | 1 (0.8%) | 0.29 | 539 |
| 50 | 1.24 | 3.78 | 35100 | 55933 | 31128 | 51631 | 1 (0.4%) | 0.61 | 531 |
| 100 | 0.55 | 2.01 | 40181 | 62797 | 37932 | 63107 | 77 (63.6%) | 0.47 | 550 |

Page times by kind of page (p50 / p95 ms):

| Scouts | home | top | player | team | game | chat |
|---|---|---|---|---|---|---|
| 1 | 74 / 80 | 978 / 1635 | 1137 / 1448 | 460 / 518 | 1437 / 1437 | 994 / 3551 |
| 5 | 98 / 744 | 1262 / 4966 | 1700 / 5845 | 438 / 1258 | 4359 / 11537 | 1811 / 2573 |
| 10 | 324 / 1442 | 5276 / 8121 | 4534 / 17310 | 475 / 2176 | 15923 / 20930 | 2935 / 3836 |
| 25 | 4370 / 11840 | 13122 / 31191 | 29518 / 33970 | 8944 / 28239 | 40224 / 45601 | 12469 / 22414 |
| 50 | 27742 / 41662 | 35303 / 56237 | 45957 / 52203 | 29755 / 39720 | 36935 / 58892 | 20391 / 57154 |
| 100 | 40679 / 53867 | 36348 / 62717 | 55404 / 69104 | 33376 / 55406 | 33388 / 44275 | 62717 / 62797 |

Failed requests by status: 1 scouts: {'500': 1}; 5 scouts: {'500': 3, 'ReadError': 1}; 10 scouts: {'500': 3}; 25 scouts: {'500': 1}; 50 scouts: {'500': 1}; 100 scouts: {'500': 33, 'ReadError': 7, 'ReadTimeout': 36, 'RemoteProtocolError': 1}
