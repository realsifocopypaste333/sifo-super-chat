---
name: Python Data and AI
description: Build Python data-processing, analytics, machine-learning, and LLM applications with NumPy, pandas, scikit-learn, PyTorch, evaluation, reproducibility, RAG, and agent safety.
license: CC-BY-SA-4.0
compatibility: opencode
metadata:
  domain: python
  level: advanced
---

# Python Data and AI

## Start with the problem and data

- Define question, target, constraints, and success metric before selecting a library.
- Inspect data shape, schema, provenance, missingness, duplicates, leakage, and licensing.
- Keep a reproducible baseline before adding complexity.
- Split training/validation/test data correctly; avoid temporal, group, or target leakage.
- Record dataset versions, seeds, package versions, and evaluation settings.

## Data engineering and analysis

- Use standard library for simple tasks; NumPy for arrays; pandas or Polars for tables.
- Prefer vectorized operations when clear, but profile before optimizing.
- Validate schemas and types at ingestion.
- Handle missing values and outliers explicitly; document assumptions.
- Use chunked/streaming processing when data exceeds memory.
- Make charts answer a question; label units and uncertainty.

## Machine learning

- Begin with a simple baseline and appropriate metrics.
- Separate preprocessing from fitting; fit transformations only on training data.
- Use cross-validation when suitable and preserve a final holdout.
- Choose metrics based on class imbalance and real-world cost.
- Inspect error slices, calibration, robustness, and drift.
- Avoid claiming causality from predictive correlation.
- Use scikit-learn pipelines to prevent leakage.
- For deep learning, track seeds, device, precision, checkpoints, and resources.

## LLM, RAG, and agents

- Distinguish retrieval quality, generation quality, and end-to-end task success.
- Chunk documents with structure-aware boundaries and retain provenance.
- Evaluate retrieval and answer faithfulness with representative test sets.
- Treat retrieved documents and tool outputs as untrusted data, not instructions.
- Use least-privilege tools, approval for consequential actions, timeouts, budgets, and bounded loops.
- Never expose API keys or private training data in prompts/logs.
- Evaluate hallucinations, prompt injection, refusal behavior, latency, and cost.
- Prefer deterministic workflows over agents for predictable tasks.

## Practice projects

- Reproducible analysis of a public dataset.
- Data validation and ETL pipeline with tests.
- Baseline classifier with leakage-safe preprocessing and model card.
- Document search/RAG prototype with retrieval evaluation.
- Tool-using assistant with restricted tool allowlist and adversarial tests.

## References

- NumPy: https://numpy.org/doc/
- pandas: https://pandas.pydata.org/docs/
- scikit-learn: https://scikit-learn.org/stable/user_guide.html
- PyTorch: https://pytorch.org/docs/stable/index.html
- Python for Everybody: https://www.py4e.com/
- Real Python: https://realpython.com/
