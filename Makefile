# make              set up the toolchain if needed, then build everything into out/
#                   (only if params.toml, the code, POLE_D or ARGS changed since the last build)
# make POLE_D=32    same, for a 32 mm pole
# make ARGS="--set phone.width_max=90 --no-previews"
# make test         run the test suite (a few minutes)
# make clean        delete the generated models (the next make builds from scratch)

PY     := venv/bin/python
POLE_D ?=
ARGS   ?=
BUILD_ARGS := $(strip $(if $(POLE_D),--pole-d $(POLE_D)) $(ARGS))

.PHONY: all build setup test test-fast clean

all: build

setup: venv/.ready

venv/.ready: requirements.txt setup.sh
	./setup.sh
	touch $@

# cad_build runs polemount.build only if the contents of these inputs, or the
# arguments, changed since the last build that succeeded (it fails if any check
# fails)
build: venv/.ready
	@$(PY) -m cad_build polemount.build --inputs params.toml requirements.txt polemount -- $(BUILD_ARGS)

test: setup
	$(PY) -m pytest

test-fast: setup
	$(PY) -m pytest -m "not slow"

clean:
	rm -rf out
