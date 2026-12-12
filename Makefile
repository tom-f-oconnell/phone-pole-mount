# make              set up the toolchain if needed, then build everything into out/
#                   (only if params.toml, the code, POLE_D or ARGS changed since the last build)
# make POLE_D=32    same, for a 32 mm pole
# make ARGS="--set phone.width_max=90 --no-previews"
# make test         run the test suite (a few minutes)
# make clean        delete the generated models (the next make builds from scratch)

PY     := venv/bin/python
POLE_D ?=
ARGS   ?=
SRC    := $(wildcard params.toml) $(wildcard polemount/*.py)
BUILD_ARGS := $(strip $(if $(POLE_D),--pole-d $(POLE_D)) $(ARGS))

.PHONY: all build setup test test-fast clean FORCE

all: build

setup: venv/.ready

venv/.ready: requirements.txt setup.sh
	./setup.sh
	touch $@

build: out/.built
	@echo "out/ is up to date"

# touched only when the build succeeds (it fails if any check fails)
out/.built: $(SRC) out/.args venv/.ready
	$(PY) -m polemount.build $(BUILD_ARGS)
	touch $@

# rewritten only when POLE_D or ARGS differ from the last build's, so that
# changing them alone builds again
out/.args: FORCE
	@mkdir -p $(@D)
	@printf '%s\n' '$(subst ','\'',$(BUILD_ARGS))' | cmp -s - $@ || printf '%s\n' '$(subst ','\'',$(BUILD_ARGS))' > $@

test: setup
	$(PY) -m pytest

test-fast: setup
	$(PY) -m pytest -m "not slow"

clean:
	rm -rf out
