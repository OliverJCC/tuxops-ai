# ADR-0001: Python project structure and dependency management

## Status

Accepted

## Context

TuxOps AI requires a maintainable, reproducible, and extensible
Python development environment for Linux infrastructure
monitoring and AI-powered troubleshooting.

## Decision

- Use Python 3.12 as the initial supported runtime.
- Use uv for dependency and virtual environment management.
- Use a src-based package layout.
- Use setuptools as the build backend.
- Use Ruff, mypy, and pytest for code quality and testing.
- Start with a modular architecture before introducing
  independently deployed services.

## Alternatives considered

- System Python with pip and venv.
- Flat package layout.
- Multiple independent services from the beginning.

## Consequences

- Reproducible dependency resolution through uv.lock.
- Separation from the operating system Python environment.
- Explicit package boundaries.
- Additional initial configuration.
- Future services can be extracted as requirements evolve.
