"""Eval harness — the promote-to-production gate.

Runs declarative golden scenarios through the *real* workflow engine against
deterministic fakes, and asserts each reaches its expected outcome. Offline and
seeded: identical results every run. `python -m yuno.eval` is the gate.
"""
