;; .guix/manifest.scm — the toolchain norma's gates and release run in.
;;
;; The gates invoke `guile` for the Scheme core and its tests, `python3` for
;; the CLI and hook tests, `git` for `check-syntax` (which reads its file list
;; from `git ls-files`), `gnu-make` to run the gates, and `coreutils` to back
;; the shell in the `check-syntax` loop. The release additionally builds the
;; adapter with `pnpm` and `node`, and builds the Python distributions with
;; `uv` — all three come from here so a job cannot resolve a different version
;; than a local run does.
;;
;; Versions follow the hosts each half serves, not whatever is newest: node
;; satisfies the harness's `>=24.9.0` (the DSH pin's own requirement), uv is
;; 0.10.12 — the version Hermes carries, which the channel also ships — and
;; python is the channel's 3.12, which norma's `>=3.9` accepts. Asking for a
;; version the channel does not carry would mean building it, and the point of
;; this file is that nothing here is built from a guess.
;;
;; `pnpm` resolves from the organisation's channel — `Astra-Lab-Group/astra-guix`,
;; checked out at the commit `.guix/channel-pin` names by `scripts/ci/fetch-channel.sh`
;; and read through `-L .guix/channel`. pnpm is what that channel exists to hold: the
;; first thing a public project of ours needed that upstream Guix does not carry
;; (`guix package -A ^pnpm` is empty). Keeping the recipe here instead would be a
;; second copy of it, and the two would drift the moment either moved.
;;
;; Packages use explicit module qualifiers: a bare name forces the reader to
;; know which module exports it. The variable names are what the modules
;; export, which is not what `guix show` reports: that prints the package's
;; `name` field (`guile`, `python`), while the bindings are `guile-3.0` and
;; `python`. Checked by evaluating each in a REPL rather than by reading
;; `guix show`, because the two answer different questions.
;;
;; Expanding this list costs every consumer substituted downloads on a cold
;; run — add entries a gate actually invokes, not entries that look tidy.

(packages->manifest
 (list (@ (astra packages pnpm) pnpm-11.28)
       (@ (gnu packages guile) guile-3.0)
       (@ (gnu packages node) node)
       (@ (gnu packages python) python)
       (@ (gnu packages build-tools) uv)
       (@ (gnu packages version-control) git)
       (@ (gnu packages base) gnu-make)
       (@ (gnu packages base) coreutils)))
