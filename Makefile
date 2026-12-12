# make              set up the toolchain if needed, then build everything
# make POLE_D=32    same, for a 32 mm pole
# make ARGS="--set phone.width_max=90 --no-previews"
# make test         run the test suite (a few minutes)
# make clean        delete the generated models

PY     := .venv/bin/python
POLE_D ?=
ARGS   ?=

.PHONY: all build setup test test-fast clean

all: build

setup: .venv/.ready

.venv/.ready: requirements.txt setup.sh
	./setup.sh
	touch $@

build: setup
	$(PY) -m polemount.build $(if $(POLE_D),--pole-d $(POLE_D)) $(ARGS)

test: setup
	$(PY) -m pytest

test-fast: setup
	$(PY) -m pytest -m "not slow"

clean:
	rm -rf out
