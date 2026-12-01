# ADR-0255: Text files are LF everywhere

* Status: accepted
* Date: 2026-12-01
* Lane: repository hygiene ([#55](https://github.com/45ck/eija-studio/issues/55))

## Context and problem statement

`.gitattributes` said `* -text`, so Git stored and checked out every file byte for byte. Files written by Windows Python came out CRLF against LF in `HEAD`, which turned one-line edits into whole-file rewrites in diffs and once broke the workflow launcher. Three files in the index were still CRLF. The tests-and-gates inspection of 13 November left this open as #55.

## Decision drivers

* A diff shows what changed, not how the editor saved it.
* A Windows checkout and a Linux checkout hold the same bytes, so hashes and scripts agree.
* No recorded hash may change: `acceptance_snapshot.json` records the raw sha256 of `docs/verification/ACCEPTANCE_MATRIX.csv` as captured on Windows.

## Considered options

* `* text=auto eol=lf`, with binary formats named, and the one hashed CRLF file left as it is.
* `* text=auto` alone (native line endings on Windows).
* Keep `* -text` and add a pre-commit check that rejects CRLF.

## Decision outcome

Chosen option: `* text=auto eol=lf`. Git normalises text to LF in the index and writes LF in every working tree, Windows included; it detects binary files itself, and `.gitattributes` also names the image, video, font, PDF, archive and SQLite formats so a misread cannot corrupt them. `docs/verification/ACCEPTANCE_MATRIX.csv` keeps `-text`, because its raw bytes are a recorded historical snapshot. `git add --renormalize .` changed two files (`demos/prgif/cli.py`, `demos/prgif/terminal.py`) from CRLF to LF; nothing else in the index moved. The existing `merge=` lines are unchanged.

### Consequences

* Good: no more whole-file CRLF rewrites; the same bytes on every platform.
* Bad: a clone made before this change may show the two renormalised files as modified until `git rm --cached -r . && git reset --hard` (or a fresh clone).
* Revisit when: a file needs CRLF to work (a Windows `.bat` or `.cmd`); name it with `eol=crlf`.

## OSS check (required for any custom module)

No custom module: Git's own `gitattributes` (`text`, `eol`, `binary`) does all of it.

| OSS checked | Why adapter/dependency use was insufficient | Replacement or fork path |
|---|---|---|
| Git `gitattributes` | Used directly | None needed |
