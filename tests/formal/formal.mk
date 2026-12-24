# Formal checks. Included from the main Makefile; needs `tools/setup.sh formal`.
FORMAL_JOBS ?= $(shell nproc)

.PHONY: formal formal-cover formal-ref

formal:         ## riscv-formal on the core; the slowest check alone can take 40 minutes
	tests/formal/run.py core --isa rv32im --csr --jobs $(FORMAL_JOBS) $(FORMAL_ARGS)

formal-cover:   ## the core's checks are not vacuous and find injected bugs
	tests/formal/run.py core --isa rv32im --selftest --jobs $(FORMAL_JOBS)
	tests/formal/run.py core --isa rv32im --cover --jobs $(FORMAL_JOBS)

formal-ref:     ## reference core, and injected bugs that must be found
	tests/formal/run.py single --jobs $(FORMAL_JOBS)
	tests/formal/run.py single --selftest --jobs $(FORMAL_JOBS)
