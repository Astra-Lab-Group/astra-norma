# Build targets.
#
# The pairing gate needs Python 3; the core and its tests need Guile.

PYTHON ?= python3
GUILE ?= guile
GUILE_FLAGS ?= --no-auto-compile -L src

.DEFAULT_GOAL := help
.PHONY: help check check-pairing check-pairing-probes check-syntax test record-pairing site clean

help:
	@echo "make check               every gate: pairing, probes, syntax, tests"
	@echo "make test                every contract test (the portability one needs adapters/dsh built)"
	@echo "make check-pairing       bilingual pairing gate"
	@echo "make check-pairing-probes prove the pairing gate rejects drift"
	@echo "make check-syntax        read every Scheme file to the end"
	@echo "make record-pairing      re-record the confirmed pairing hashes"
	@echo "make site                build the documentation site (needs uvx)"
	@echo "make clean               remove build outputs"

check: check-pairing check-pairing-probes check-syntax test

check-pairing:
	$(PYTHON) scripts/verify-pairing.py

# A gate that passes while checking nothing is the failure mode this catches.
check-pairing-probes:
	$(PYTHON) scripts/pairing-selftest.py

# A missing or extra parenthesis is caught here, with a line number, before any
# test runs.
check-syntax:
	@for f in $$(git ls-files '*.scm'); do \
	  $(GUILE) --no-auto-compile -c "(with-input-from-file \"$$f\" read)" || exit 1; \
	done
	@echo "scheme syntax ok"

test:
	$(GUILE) $(GUILE_FLAGS) tests/core.scm
	$(GUILE) $(GUILE_FLAGS) tests/session.scm
	$(PYTHON) tests/test_cli.py
	$(PYTHON) tests/test_hooks.py
	$(PYTHON) tests/test_layout.py
	$(PYTHON) tests/test_vocabulary.py
	$(PYTHON) tests/test_component.py
	$(PYTHON) tests/test_portability.py

record-pairing:
	$(PYTHON) scripts/verify-pairing.py --write

# The site shows what the pairing gate proved; both languages are published.
site:
	uvx --from mkdocs --with mkdocs-material --with pymdown-extensions \
	  mkdocs build --clean --strict

clean:
	rm -rf lib dist build
