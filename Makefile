# Epistemic PRs — judge path: `make demo` needs no API key.
.PHONY: demo packets seed verify test viewer clean

# Rebuild the worked examples, bake the viewer, and open it when available.
demo: packets viewer
	@viewer_path="$$(pwd)/dist/index.html"; \
	platform="$$(uname -s 2>/dev/null || true)"; \
	case "$$platform" in \
		Darwin) opener="open" ;; \
		Linux) opener="xdg-open" ;; \
		*) opener="" ;; \
	esac; \
	if [ -n "$$opener" ] && command -v "$$opener" >/dev/null 2>&1; then \
		"$$opener" "$$viewer_path" >/dev/null 2>&1 \
			|| printf 'Viewer: %s\n' "$$viewer_path"; \
	else \
		printf 'Viewer: %s\n' "$$viewer_path"; \
	fi

packets:
	uv run python demo/build.py

# Initialize a fresh demo working KB (git repo) from the pinned fixture.
seed:
	uv run epr init --demo

# Full offline verification: regenerate, test, and bake the viewer.
verify: packets test viewer

test:
	uv run --extra dev pytest -q

viewer:
	uv run python viewer/build.py

clean:
	rm -rf work dist
