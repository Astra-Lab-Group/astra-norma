# Build targets.
#
# The pairing gate needs Python 3; the core and its tests need Guile.

PYTHON ?= python3
GUILE ?= guile
GUILE_FLAGS ?= --no-auto-compile -L src

.DEFAULT_GOAL := help
.PHONY: help check check-pairing check-syntax test record-pairing clean

help:
	@echo "make check           every gate: pairing, syntax, tests"
	@echo "make test            core contract tests"
	@echo "make check-pairing   bilingual pairing gate"
	@echo "make check-syntax    read every Scheme file to the end"
	@echo "make record-pairing  re-record the confirmed pairing hashes"
	@echo "make clean           remove build outputs"

check: check-pairing check-syntax test

check-pairing:
	$(PYTHON) scripts/verify-pairing.py

# A missing or extra parenthesis is caught here, with a line number, before any
# test runs.
check-syntax:
	@for f in $$(git ls-files '*.scm') src/norma.scm tests/core.scm; do \
	  $(GUILE) --no-auto-compile -c "(with-input-from-file \"$$f\" read)" || exit 1; \
	done
	@echo "scheme syntax ok"

test:
	$(GUILE) $(GUILE_FLAGS) tests/core.scm

record-pairing:
	$(PYTHON) scripts/verify-pairing.py --write

clean:
	rm -rf lib dist build
