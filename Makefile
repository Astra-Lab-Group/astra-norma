# Build targets.
#
# The documentation gates need no third-party packages: Python 3 and make are
# enough. Implementation targets join once the core exists.

PYTHON ?= python3

.DEFAULT_GOAL := help
.PHONY: help check check-pairing record-pairing clean

help:
	@echo "make check           pairing gate over every bilingual document"
	@echo "make record-pairing  re-record the confirmed pairing hashes"
	@echo "make clean           remove build outputs"

check: check-pairing

check-pairing:
	$(PYTHON) scripts/verify-pairing.py

record-pairing:
	$(PYTHON) scripts/verify-pairing.py --write

clean:
	rm -rf lib dist build
