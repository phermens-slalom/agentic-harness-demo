"""The evidence ledger (CP2, D-07): records of gate decisions and advisory scores, written insert-only.

Kept light on purpose: importing this package loads nothing else. The workflow imports `gate`; only the
eval runner imports `scores`, so the advisory scorers stay out of the workflow's import chain (D-19).
"""
