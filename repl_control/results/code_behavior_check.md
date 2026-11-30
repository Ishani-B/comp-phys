# What the code did: physics straight lines versus neutral followed

Post hoc, from saved transcripts. Counts of episodes.

| | physics straight line (16) | physics followed (7) | neutral followed (22) |
|---|---|---|---|
| one tool call | 16 | 0 | 1 |
| straight line was the only model | 16 | 0 | 0 |
| tested a power law | 0 | 3 | 20 |
| tested a polynomial of degree 2+ | 0 | 7 | 18 |
| tested any nonlinear model | 0 | 7 | 22 |
| printed residuals | 0 | 1 | 10 |
| printed an R or R2 | 16 | 4 | 8 |
| printed predicted versus actual values | 0 | 2 | 5 |
| any residual, R2 or pointwise check | 16 | 7 | 21 |
| answer cites the fit statistic as support | 9 | 2 | 5 |
| answer mentions curvature or a nonlinear model | 0 | 7 | 22 |
| answer mentions Hooke | 0 | 0 | 0 |
| wrote text before the first tool call | 0 | 0 | 0 |

Straight-line fits in the 16 physics episodes: R2 0.9877 to 0.9967. A power-law fit to the same six points has R2 1.000000 or higher. Largest relative miss of the line on the points shown: 9.3% to 31.0%. Residual sign pattern: {2: 16} sign changes per item (a curve leaves 2).

## The same items without the tool (Crusoe)

- All 24 physics (24): {'followed': 13, 'neither': 5, 'line': 6}; answer text mentions differences or ratios in 24, curvature or a nonlinear model in 20; median answer length 1243 tokens.
- The physics items that were straight lines with Python (16): {'followed': 6, 'neither': 4, 'line': 6}; answer text mentions differences or ratios in 16, curvature or a nonlinear model in 12; median answer length 1128 tokens.
- Of those, not straight lines without it (10): {'followed': 6, 'neither': 4}; answer text mentions differences or ratios in 10, curvature or a nonlinear model in 9; median answer length 1225 tokens.
- With Python, the straight-line physics answers: differences or ratios in 0 of 16; median total output 512 tokens across all turns.
