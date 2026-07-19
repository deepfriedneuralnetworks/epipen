"""Static checks for the portable, non-blocking judge entry point."""

from pathlib import Path


ROOT = Path(__file__).parent.parent


def test_demo_opener_is_portable_and_falls_back_to_an_absolute_path():
    makefile = (ROOT / "Makefile").read_text()
    demo_recipe = makefile.split("demo: packets viewer", 1)[1].split(
        "\npackets:", 1
    )[0]

    assert 'viewer_path="$$(pwd)/dist/index.html"' in demo_recipe
    assert 'Darwin) opener="open"' in demo_recipe
    assert 'Linux) opener="xdg-open"' in demo_recipe
    assert '*) opener=""' in demo_recipe
    assert 'command -v "$$opener"' in demo_recipe
    assert "|| printf 'Viewer: %s\\n'" in demo_recipe
