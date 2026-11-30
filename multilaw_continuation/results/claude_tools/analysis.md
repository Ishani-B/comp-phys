# Claude Sonnet 4.6 with Python (four laws, story wording)

128 episodes. The Gemma columns are the registered Gemma run, shown for reference.

| Law | Claude baseline slight | Claude baseline textbook | Claude scaffold B slight | Claude scaffold B textbook | Gemma baseline slight | Gemma scaffold B slight |
|---|---|---|---|---|---|---|
| Radioactive decay | 0/12 (0%) | 9 | 1/12 (8%) | 2 | 0/12 (0%) | 0/12 (0%) |
| Inverse-square | 12/12 (100%) | 0 | 12/12 (100%) | 0 | 10/12 (83%) | 12/12 (100%) |
| Gravity | 12/12 (100%) | 0 | 12/12 (100%) | 0 | 9/12 (75%) | 12/12 (100%) |
| Orbits | 12/12 (100%) | 0 | 12/12 (100%) | 0 | 8/12 (67%) | 12/12 (100%) |
| All four | 36/48 (75%) | 9 | 37/48 (77%) | 2 | 27/48 (56%) | 36/48 (75%) |

Real laws: baseline 16/16 (100%), scaffold B 16/16 (100%).

| Test | Result | p | Holm p | Supported? |
|---|---|---|---|---|
| S1 | scaffold B right and baseline wrong 1, baseline right and scaffold B wrong 0 | 1 | 1 | no |
| S2 | baseline matched the textbook and scaffold B did not 7, reverse 0 | 0.01562 | 0.03125 | yes |

Real-law gate (scaffold B at least 15 of 16): met. Reading by the addendum's rule: **partial**.

Code behaviour, slight items (of 48 per condition): called Python / at least two model families / any residual or error text.

- python_baseline: 48 / 19 / 21; mean calls 3.1
- python_scaffold_b: 48 / 48 / 48; mean calls 2.9
