# ADR 0001: CLI-first, API-ready
Decision: services are plain Python modules; the CLI is the first interface.
FastAPI is added later as a thin layer over the same services.
Reason: faster path to the Month 3 vertical slice; easier testing.
