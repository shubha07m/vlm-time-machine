# Architecture

## Project Rules

- Build a usable zero-shot product first.
- Collect reviewed user feedback for VLM post-training.
- Develop product and training capabilities in parallel.
- Prioritize portability across CPU, MPS and CUDA where supported.
- Never hardcode machine-specific paths.
- Maintain versioned, platform-aware dependencies.
- Create files and abstractions only when required.
- Keep code readable, modular and consistently documented.
- Maintain independent evaluation data.
- Update documentation after major development episodes.
- Use dev for development and main for verified milestones.
- Use authorized computing resources and data.

## Current File Tree

vlm-time-machine/
  README.md
  ARCHITECTURE.md
  PROGRESS.md
  .gitignore

## File Responsibilities

- README.md: User-facing product and usage documentation.
- ARCHITECTURE.md: Engineering rules, file responsibilities,
  major methods, interfaces and design decisions.
- PROGRESS.md: Verified progress and machine-independent
  development continuity.
- .gitignore: Excludes local and generated files.

## Major Methods

None implemented yet.

## Technology Decisions

Pending hardware inspection and model selection.
