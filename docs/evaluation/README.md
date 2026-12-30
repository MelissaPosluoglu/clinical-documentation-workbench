# Clinical Information Extraction Evaluation

## Methodology

The benchmark contains six synthetic clinical documents with 14 manually specified reference entities.

Predictions are matched by category, normalized entity name, assertion, dosage and frequency. Duplicate predictions are counted separately. Provider failures produce no predictions and remain visible in the evaluation results.

## Results

| Metric | Rule-based baseline | Ollama Llama 3.2 3B |
|---|---:|---:|
| True positives | 8 | 9 |
| False positives | 0 | 2 |
| False negatives | 6 | 5 |
| Failed cases | 0 | 1 |
| Exact document matches | 4 | 4 |
| Precision | 100.00% | 81.82% |
| Recall | 57.14% | 64.29% |
| F1 score | 72.73% | 72.00% |
| Strict evidence match rate among true positives | 100.00% | 100.00% |
| Total runtime (seconds) | 0.0011 | 129.1926 |

## Per-case results

Counts are shown as TP / FP / FN.

| Case | Description | Rule-based | Ollama | Ollama error |
|---|---|---|---|---|
| EVAL-001 | Complete structured clinical note | 3 / 0 / 0 | 3 / 0 / 0 | None |
| EVAL-002 | Negation and missing medication details | 3 / 0 / 0 | 3 / 0 / 0 | None |
| EVAL-003 | Uncertain and historical statements | 2 / 0 / 0 | 0 / 2 / 2 | None |
| EVAL-004 | Clinical terminology outside baseline vocabulary | 0 / 0 / 3 | 3 / 0 / 0 | None |
| EVAL-005 | Alternative clinical section headings | 0 / 0 / 3 | 0 / 0 / 3 | Ollama returned invalid or unsupported evidence. |
| EVAL-006 | Administrative note without clinical entities | 0 / 0 / 0 | 0 / 0 / 0 | None |

## Interpretation

- The language model achieved higher recall in this run.
- The rule-based baseline achieved higher precision and a slightly higher F1 score.
- One language-model request failed. The failure was retained rather than excluded from the benchmark.
- Both approaches achieved exact reference quote matches for all their true-positive entities.
- The measured runtime demonstrates the computational cost of local CPU-based inference in this environment.

## Reproduction

From the backend directory:

```bash
python -m app.evaluate --provider rule-based --output ../docs/evaluation/rule-based.json

python -m app.evaluate --provider ollama --model llama3.2:3b --output ../docs/evaluation/ollama-llama3.2-3b.json
```

The recorded model was llama3.2:3b, observed local model identifier prefix a80c4f17acd5. Inference used CPU mode and temperature zero.

## Limitations

This is a small, handcrafted technical benchmark, not an independently annotated or clinically validated dataset. Cases were deliberately selected to exercise known capabilities and limitations.

Exact source matching does not establish clinical correctness. Runtime measurements represent a single run on the local machine.

Dataset hashes identify the exact input file bytes used during evaluation and may differ between platforms with different line endings.

All records are synthetic. Results must not be interpreted as evidence of clinical safety or diagnostic accuracy.
