# ADR 0002: FastAPI and shared Module 1 service

Status: Accepted and implemented.

FastAPI is a thin HTTP adapter over `Module1Service`, while the existing CLI
uses the same service for database operations. Authentication uses signed
bearer tokens and PBKDF2-SHA256 password hashes. The React frontend communicates
only with the API and never receives password hashes or server secrets.
