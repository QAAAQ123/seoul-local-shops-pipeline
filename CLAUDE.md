# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project status

The repository is at its initial scaffold stage: it contains only `README.md`, `LICENSE` (MIT), and the standard GitHub Python `.gitignore`. There is no source code, dependency manifest, build system, linter config, or test suite yet, so there are no build/lint/test commands to run. When these are added, update this file with the actual commands (including how to run a single test).

## Purpose (from README)

A data pipeline that tracks business changes for small merchants and everyday-life businesses (소상공인·생활밀접업종) across Seoul by region, and the growth and decline of commercial districts (상권).

The goal is to continuously collect and integrate Seoul's public commercial-district data (서울시 상권 관련 공공데이터), producing a data flow that makes it possible to trace how both commercial districts and individual businesses change over time.

Implications for design work:
- Ingestion is recurring, not one-off. Prefer idempotent, incremental loads that keep history (snapshots or change records) over overwriting the latest state, since tracking change over time is the core requirement.
- Data is integrated from multiple public sources at two levels: the district/region level and the individual-business level. Joining those levels is a central concern.

## Conventions

- The project language is Python (implied by the `.gitignore` template; no package manager chosen yet).
- Project documentation (README) is written in Korean. Keep user-facing docs in Korean unless asked otherwise.
