;; .guix/manifest.scm — the toolchain the norma gates run in.
;;
;; The gates invoke three things: `guile` for the Scheme core and its tests, `python3`
;; for the CLI and hook tests, and `git` for `check-syntax`, which reads the file list
;; from `git ls-files`. `gnu-make` runs the gates themselves and `coreutils` backs the
;; shell in the `check-syntax` loop.
;;
;; Expanding this list costs every consumer substituted downloads on a cold run, so an
;; entry belongs here only when a gate actually invokes it.
;;
;; Packages use explicit module qualifiers: a bare name forces the reader to know which
;; module exports it. The variable names are what the modules export, which is not what
;; `guix show` reports: that prints the package's `name` field (`guile`, `python`), while
;; the binding is `guile-3.0` and `python`. Checked by evaluating each in a REPL rather
;; than by reading `guix show`, because the two answer different questions.

(packages->manifest
 (list (@ (gnu packages guile) guile-3.0)
       (@ (gnu packages python) python)
       (@ (gnu packages version-control) git)
       (@ (gnu packages base) gnu-make)
       (@ (gnu packages base) coreutils)))
