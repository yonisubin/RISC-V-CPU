# Formal checks. Included from the main Makefile; needs `tools/setup.sh formal`.
FORMAL_JOBS ?= $(shell nproc)

.PHONY: formal formal-full formal-cover formal-ref

formal:         ## riscv-formal on the core, RV32I
	tests/formal/run.py core --jobs $(FORMAL_JOBS)

formal-full:    ## with M and CSRs; the core needs RVFI ports for this
	tests/formal/run.py core --isa rv32im --csr --jobs $(FORMAL_JOBS)

formal-cover:   ## the core's checks are not vacuous and find injected bugs
	tests/formal/run.py core --selftest --jobs $(FORMAL_JOBS)
	tests/formal/run.py core --cover --jobs $(FORMAL_JOBS)

formal-ref:     ## reference core, and injected bugs that must be found
	tests/formal/run.py single --jobs $(FORMAL_JOBS)
	tests/formal/run.py single --selftest --jobs $(FORMAL_JOBS)
