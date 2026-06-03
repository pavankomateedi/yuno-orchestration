"""API layer — FastAPI adapters (routes, schemas) + the composition root.

This is the outermost layer: it depends on everything inner and wires concrete
adapters into the application services. Keep route handlers thin — delegate to
use cases.
"""
