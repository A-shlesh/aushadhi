# Blind AI judge: ours vs base (Qwen 3.5 397B on Adaption)

Each pair judged twice with A/B swapped; a pair counts as a win only if both orders agree, otherwise a tie.

| Lang | Pairs | Ours wins | Base wins | Ties | Ours win rate (ties half) | Pairs with a meaning error: ours / base |
|---|---|---|---|---|---|---|
| English | 50 | 25 | 13 | 12 | 62.0% | 28 / 18 |
| Kannada | 50 | 36 | 6 | 8 | 80.0% | 38 / 48 |
| Hindi | 50 | 33 | 10 | 7 | 73.0% | 43 / 47 |
| All | 150 | 94 | 29 | 27 | 71.7% | 109 / 113 |

Calls: 300, failed: 0, credits used: 5.125

| Lang | Ours won or tied | Ours share of decisive pairs |
|---|---|---|
| English | 74.0% | 65.8% |
| Kannada | 88.0% | 85.7% |
| Hindi | 80.0% | 76.7% |
| All | 80.7% | 76.4% |
