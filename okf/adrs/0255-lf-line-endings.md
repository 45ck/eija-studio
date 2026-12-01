---
type: Architecture Decision Record
title: 'ADR-0255: Text files are LF everywhere'
description: '`.gitattributes` said `* -text`, so Git stored and checked out every file byte for byte.'
resource: repo://docs/adr/0255-lf-line-endings.md
tags:
- adr
- accepted
status: stable
generated:
  by: process:eija-okf-sync
sources:
- resource: repo://docs/adr/0255-lf-line-endings.md
  title: 0255-lf-line-endings.md
  hash_method: lf-sha256-v1
  sha256: 2b6a0f54e422469415a68cc64be21e70c0cf740000e7f5c679c683cdf8566b38
notes_baseline: 612baed5556c3a5ac8b6cce8d79aca5056208dd5ff64fab1b179c89de56582e2
---

# ADR-0255: Text files are LF everywhere

<!-- okf:generated:begin facts -->
| | |
|---|---|
| Status | accepted |
| Date | 2026-12-01 |
| Lane | repository hygiene ([#55](https://github.com/45ck/eija-studio/issues/55)) |
| Source | `repo://docs/adr/0255-lf-line-endings.md` |

## Decision outcome (verbatim)

> Chosen option: `* text=auto eol=lf`. Git normalises text to LF in the index and writes LF in every working tree, Windows included; it detects binary files itself, and `.gitattributes` also names the image, video, font, PDF, archive and SQLite formats so a misread cannot corrupt them. `docs/verification/ACCEPTANCE_MATRIX.csv` keeps `-text`, because its raw bytes are a recorded historical snapshot. `git add --renormalize .` changed two files (`demos/prgif/cli.py`, `demos/prgif/terminal.py`) from CRLF to LF; nothing else in the index moved. The existing `merge=` lines are unchanged.

## Sections

* Context and problem statement
* Decision drivers
* Considered options
* Decision outcome
* OSS check (required for any custom module)

## Code and docs mentioned

Existence-checked by the gate; not hashed (an ADR is a decision record, not a description of current code).

* `repo://demos/prgif/cli.py`
* `repo://demos/prgif/terminal.py`
* `repo://docs/verification/ACCEPTANCE_MATRIX.csv`
<!-- okf:generated:end facts -->

## Notes

_No curated notes yet._

<!-- okf:generated:begin links -->
_No generated cross-references._
<!-- okf:generated:end links -->
