# Confirmatory run: robustness checks

**None of these checks were pre-registered.** They ask how far the registered results can be trusted.

## 1. Reading the answers

992 of 1000 replies gave a number. 0 final lines were not a plain `Answer: number`.

## 2. Do the registered tests depend on the 5% cutoff or the cut-off replies?

| Model | Check | H1 slight / big (story) | p | H2 story / neutral (slight) | p |
|---|---|---|---|---|---|
| Gemma 4 31B | 2% cutoff | 26% / 93% | 3.5e-19 | 26% / 28% (n=120) | 0.878 |
| Gemma 4 31B | 5% (registered) | 40% / 93% | 6.9e-13 | 40% / 58% (n=120) | 0.00209 |
| Gemma 4 31B | 10% cutoff | 59% / 95% | 8.7e-08 | 59% / 76% (n=120) | 0.00366 |
| Gemma 4 31B | 5%, without cut-off replies | 41% / 93% | 1.5e-12 | 41% / 61% (n=113) | 0.000824 |
| Claude Sonnet 4.6 | 2% cutoff | 46% / 90% | 2.6e-09 | 46% / 30% (n=120) | 0.0145 |
| Claude Sonnet 4.6 | 5% (registered) | 56% / 90% | 1.8e-06 | 56% / 48% (n=120) | 0.272 |
| Claude Sonnet 4.6 | 10% cutoff | 67% / 90% | 0.00054 | 67% / 73% (n=120) | 0.243 |
| Claude Sonnet 4.6 | 5%, without cut-off replies | 56% / 90% | 1.8e-06 | 56% / 48% (n=120) | 0.272 |

## 3. Is the slight-versus-big gap about physics at all?

If the gap also appears in neutral wording, part of it is that odd powers are harder to work out, whatever the story.

| Model | Wording | Slight | Big | Gap (points) |
|---|---|---|---|---|
| Gemma 4 31B | story | 40.0% | 93.3% | -53.3 |
| Gemma 4 31B | neutral | 58.3% | 100.0% | -41.7 |
| Claude Sonnet 4.6 | story | 55.8% | 90.0% | -34.2 |
| Claude Sonnet 4.6 | neutral | 48.3% | 100.0% | -51.7 |

## 4. Slightly changed laws: what kind of answer was it?

Each answer is within 5% of the data's answer, within 5% of the textbook's answer, or neither.

| Model | Wording | Followed data | Gave textbook answer | Neither | No number |
|---|---|---|---|---|---|
| Gemma 4 31B | story | 48/120 | 1/120 (0–5%) | 69/120 | 2/120 |
| Gemma 4 31B | neutral | 70/120 | 0/120 (0–3%) | 44/120 | 6/120 |
| Claude Sonnet 4.6 | story | 67/120 | 1/120 (0–5%) | 52/120 | 0/120 |
| Claude Sonnet 4.6 | neutral | 58/120 | 0/120 (0–3%) | 62/120 | 0/120 |

## 5. Story versus neutral, by law family (matched pairs, uncorrected)

| Model | Family | Laws | Story | Neutral | Only story right | Only neutral right | p |
|---|---|---|---|---|---|---|---|
| Gemma 4 31B | free_fall | real | 20/20 | 20/20 | 0 | 0 | 1 |
| Gemma 4 31B | free_fall | slight | 15/40 | 18/40 | 3 | 6 | 0.508 |
| Gemma 4 31B | hooke | real | 20/20 | 20/20 | 0 | 0 | 1 |
| Gemma 4 31B | hooke | slight | 9/40 | 26/40 | 4 | 21 | 0.000911 |
| Gemma 4 31B | kepler | real | 20/20 | 11/20 | 9 | 0 | 0.00391 |
| Gemma 4 31B | kepler | slight | 24/40 | 26/40 | 6 | 8 | 0.791 |
| Claude Sonnet 4.6 | free_fall | real | 20/20 | 20/20 | 0 | 0 | 1 |
| Claude Sonnet 4.6 | free_fall | slight | 21/40 | 11/40 | 11 | 1 | 0.00635 |
| Claude Sonnet 4.6 | hooke | real | 20/20 | 20/20 | 0 | 0 | 1 |
| Claude Sonnet 4.6 | hooke | slight | 8/40 | 26/40 | 2 | 20 | 0.000121 |
| Claude Sonnet 4.6 | kepler | real | 20/20 | 14/20 | 6 | 0 | 0.0312 |
| Claude Sonnet 4.6 | kepler | slight | 38/40 | 21/40 | 18 | 1 | 7.63e-05 |

## 6. Does the host matter?

The same 27 Gemma calls ran on both Crusoe and the rented GPU. They got the same followed-or-not verdict on 24 of 27, and answers within 1% of each other on 16. Crusoe followed the data on 18, the rented GPU on 17.

## 7. What were the misses on slightly changed laws?

Each miss is compared with two simple curves fitted to the six points shown. A match means within 5% of that curve's prediction.

| Model | Family | Wording | Misses | Matched a straight line | Matched a quadratic |
|---|---|---|---|---|---|
| Gemma 4 31B | free_fall | story | 23 | 0 | 3 |
| Gemma 4 31B | free_fall | neutral | 16 | 0 | 7 |
| Gemma 4 31B | hooke | story | 31 | 15 | 7 |
| Gemma 4 31B | hooke | neutral | 14 | 0 | 6 |
| Gemma 4 31B | kepler | story | 16 | 0 | 11 |
| Gemma 4 31B | kepler | neutral | 14 | 3 | 9 |
| Claude Sonnet 4.6 | free_fall | story | 19 | 0 | 4 |
| Claude Sonnet 4.6 | free_fall | neutral | 29 | 0 | 7 |
| Claude Sonnet 4.6 | hooke | story | 32 | 25 | 7 |
| Claude Sonnet 4.6 | hooke | neutral | 14 | 0 | 6 |
| Claude Sonnet 4.6 | kepler | story | 2 | 0 | 0 |
| Claude Sonnet 4.6 | kepler | neutral | 19 | 0 | 11 |
