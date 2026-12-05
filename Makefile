PYTHON ?= python
ALGORITHM ?= GEO
SEED ?= 17000
.PHONY: run benchmark generate test
run:
	$(PYTHON) run.py $(if $(INSTANCE),"$(INSTANCE)" --algorithm $(ALGORITHM) --seed $(SEED),--benchmark)
benchmark:
	$(PYTHON) run.py --benchmark
generate:
	$(PYTHON) generate.py
test:
	$(PYTHON) -m unittest discover -s tests -v
