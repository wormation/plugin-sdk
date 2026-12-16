"""Regenerate guest entry points and editor declarations from the plugin world."""
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

js = Path("javascript")
py = Path("wormation_plugin_sdk")
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    subprocess.run(["npx", "--yes", "--package", "@bytecodealliance/jco@1.43.0",
                    "jco", "guest-types", "wit", "-n", "plugin", "-o", str(root / "types")],
                   check=True)
    shutil.rmtree(js / "types", ignore_errors=True)
    shutil.copytree(root / "types", js / "types")
    host, = (js / "types/interfaces").glob("*-host.d.ts")
    declarations = host.read_text()
    module, = re.findall(r"declare module '([^']+)'", declarations)
    functions = re.findall(r"export function (\w+)\(", declarations)
    exports = f'export {{ {", ".join(functions)} }} from "{module}";\n'
    (js / "guest.js").write_text(exports)
    (js / "guest.d.ts").write_text('/// <reference path="./types/plugin.d.ts" />\n' + exports)

    # componentize-py installs real imports during componentization. Its
    # generated stubs must never shadow the runtime's top-level wit module.
    subprocess.run(["uvx", "componentize-py@0.26.0", "-d", "wit", "-w", "plugin",
                    "bindings", str(root / "bindings")], check=True)
    bindings = root / "bindings"
    host, = (bindings / "wit/imports").rglob("host.py")
    namespace = ".".join(host.parent.relative_to(bindings / "wit/imports").parts)
    (py / "guest.py").write_text(
        f"from wit.exports.{namespace} import node as node\n"
        f"from wit.imports.{namespace} import host as host, types as types\n"
        "from componentize_py_types import Err as Err\n"
    )
    shutil.rmtree(py / "stubs", ignore_errors=True)
    for source in [*bindings.glob("wit/**/*.py"), bindings / "componentize_py_types.py"]:
        stub = py / "stubs" / source.relative_to(bindings).with_suffix(".pyi")
        stub.parent.mkdir(parents=True, exist_ok=True)
        stub.write_bytes(source.read_bytes().rstrip() + b"\n")
    for path in (js / "types").rglob("*.d.ts"):
        path.write_text("\n".join(line.rstrip() for line in path.read_text().splitlines()) + "\n")
