# Synthetic datasets

All six CSVs are generated locally with NumPy seed 21. They are original synthetic examples dedicated to the public domain under CC0 1.0. No real customers, properties, loans or transactions are represented. Regenerate with `python examples/generate.py` from the repository root.

| File | Suggested workflow | Exclusions and caveats |
| --- | --- | --- |
| housing | Predict price from age, area and region | Price follows a noisy linear rule |
| churn | Classify churn using customer history | The categorical plan is an artificial group |
| sales | Regress sales with day as the chronological split key | Day is excluded from predictors |
| transactions | Isolation Forest with optional flag for evaluation, or classification of flag | Remove flag from all inputs. The anomaly score is not a probability of fraud |
| loans | Classify the synthetic review indicator | Illustrates a hand-coded ratio rule. Never use for lending decisions |
| support | Predict ticket topic using keyword, length and priority | A single categorical keyword exercise, not a free-text language model |

The simulations deliberately contain strong signals. Scores describe these rules and cannot establish real-world reliability.
