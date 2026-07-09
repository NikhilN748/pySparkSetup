# Bestseller strategy (reference code)

A study copy of a bestseller-ranking Spark job, kept here to review its design
patterns — it is **not runnable from this repo**: the modules import
`common.util.*` and `strategies.bestseller.*` packages that live in the
original project.

What each file shows:

- `main_bestseller.py` — job entry point: argument parsing (tenant, period,
  dates), config loading, Spark session bootstrap.
- `bestseller_factory.py` — **Factory pattern**: picks the concrete bestseller
  model (global / category / tenant-specific) from config.
- `bestseller_builder.py` — **Builder pattern**: assembles the DataFrame
  pipeline (filters, aggregations, ranking windows) step by step.
- `bestseller_base_model.py` — abstract base class the concrete models extend
  (**Template Method pattern**).
- `global_bestseller_model.py` — a concrete model: global (non-category)
  bestseller ranking.
