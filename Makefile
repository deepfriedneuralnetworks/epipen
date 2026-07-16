# Epistemic PRs — judge path: `make demo` needs no API key.
.PHONY: demo seed verify test viewer loc clean

# Build the viewer from the committed demo packets and open it.
demo: viewer
	open dist/index.html || true

# Initialize a fresh working KB (git repo) from the pinned fixture.
seed:
	uv run epr init

# Full offline verification: tests, packet validation, viewer build, LOC gate.
verify: test loc
	uv run python viewer/build.py

test:
	uv run pytest -q

viewer:
	uv run python viewer/build.py

# Simplicity gate: core source must stay under 4k lines (kill criterion, operationalized).
loc:
	@total=$$(find src viewer/build.py viewer/app.js -name '*.py' -o -name '*.js' | xargs wc -l | tail -1 | awk '{print $$1}'); \
	echo "core LOC: $$total (limit 4000)"; \
	test $$total -le 4000

clean:
	rm -rf work dist
