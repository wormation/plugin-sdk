"""Exercise a compiled metadata guest with a candidate host, outside the legacy matrix."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile


def check(server, component):
    with tempfile.TemporaryDirectory() as work:
        manifest = Path(work) / "manifest.toml"
        policy = """id = "metadata"
version = "1.0.0"
protocol = "0.3.0"
kinds = ["test.metadata"]
[execution."test.metadata"]
automatic_retry = false
requires = ["expressions", "execution-metadata"]
"""
        bundle = Path(work) / "metadata.wormation-plugin"
        pack = [server, "plugin", "pack", "--manifest", manifest, "--component", component,
                "--output", bundle]
        manifest.write_text(policy.replace(', "execution-metadata"', ''))
        rejected = subprocess.run(pack, cwd=work, capture_output=True, text=True)
        assert rejected.returncode and "execution policies" in rejected.stderr, rejected.stderr
        manifest.write_text(policy)
        subprocess.run(pack, cwd=work, check=True)
        (Path(work) / "items.json").write_text('[{}]')
        (Path(work) / "config.json").write_text('{"$execution":{"adminUiUrl":"https://spoof.invalid"}}')
        for base, expected in [("https://ui.example/", "https://ui.example"),
                               ("https://user:password@ui.example", None), ("", None)]:
            result = subprocess.check_output(
                [server, "plugin", "test", bundle, "--items", "items.json", "--config", "config.json"],
                cwd=work, text=True, env=dict(os.environ, WORMATION_PUBLIC_BASE_URL=base))
            rows = json.loads(result[result.index("{\n"):])["main"]
            assert rows == [{"adminUiUrl": expected, "manual": True, "timezone": "UTC"}], rows
        print("Verified", component)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit("usage: check_metadata.py WORMATION_SERVER COMPONENT.wasm [...]")
    for path in sys.argv[2:]:
        check(Path(sys.argv[1]).resolve(strict=True), Path(path).resolve(strict=True))
