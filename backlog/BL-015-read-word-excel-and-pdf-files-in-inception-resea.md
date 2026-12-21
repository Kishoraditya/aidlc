---
id: BL-015
title: Read Word, Excel and PDF files in inception research
type: feature
size: M
risk: S
status: open
labels: [enhancement]
needs: sample files
---

# BL-015: Read Word, Excel and PDF files in inception research

## Why
Requirements often arrive as documents, not markdown.

## Scope
- **In:** Stdlib readers for .docx and .xlsx (zip plus XML) and text extraction from simple PDFs.
- **Out:** Third-party parsers; OCR.

## Likely files
`aidlc-kit/.aidlc/cli/inception_lib.py`

## Acceptance criteria
- When a .docx or .xlsx file is added to research, its text shall be extracted with the stdlib only.
- When a PDF can't be read, the command shall say so and not guess.

## How to show it's done
Self-tests with small fixture files.

## Before you start
Read [the backlog guide](README.md) and [CONTRIBUTING.md](../CONTRIBUTING.md). Comment on the matching issue, or open
one titled `BL-015: Read Word, Excel and PDF files in inception research`, so nobody duplicates the work.
