# Epistemic PRs — judge path: `make demo` needs no API key.
.PHONY: demo packets seed verify test viewer clean

# Rebuild the worked examples, bake the viewer, and open it when available.
demo: packets viewer
	@open dist/index.html 2>/dev/null || echo "Open dist/index.html"

packets:
	uv run python demo/build.py

# Initialize a fresh working KB (git repo) from the pinned fixture.
seed:
	uv run epr init

# Full offline verification: regenerate, test, and bake the viewer.
verify: packets test viewer

test:
	uv run --extra dev pytest -q

viewer:
	uv run python viewer/build.py

clean:
	rm -rf work dist
