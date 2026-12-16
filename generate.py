"""Regenerate guest entry points and editor declarations from the plugin world."""
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

def generate(root, wit, world, js, py):
    js.mkdir(parents=True, exist_ok=True)
    py.mkdir(parents=True, exist_ok=True)
    subprocess.run(["npx", "--yes", "--package", "@bytecodealliance/jco@1.43.0",
                    "jco", "guest-types", wit, "-n", world, "-o", str(root / "types")],
                   check=True)
    shutil.rmtree(js / "types", ignore_errors=True)
    shutil.copytree(root / "types", js / "types")
    host, = (js / "types/interfaces").glob("*-host.d.ts")
    declarations = host.read_text()
    module, = re.findall(r"declare module '([^']+)'", declarations)
    functions = re.findall(r"export function (\w+)\(", declarations)
    exports = f'export {{ {", ".join(functions)} }} from "{module}";\n'
    (js / "guest.js").write_text(exports)
    (js / "guest.d.ts").write_text(f'/// <reference path="./types/{world}.d.ts" />\n' + exports)

    # componentize-py installs real imports during componentization. Its
    # generated stubs must never shadow the runtime's top-level wit module.
    subprocess.run(["uvx", "componentize-py@0.26.0", "-d", wit, "-w", world,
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
        stub.write_text("\n".join(line.rstrip() for line in source.read_text().rstrip().splitlines()) + "\n")
    for path in (js / "types").rglob("*.d.ts"):
        path.write_text("\n".join(line.rstrip() for line in path.read_text().splitlines()) + "\n")


for contract, world, directory in [("wit", "plugin", ""), ("wit-v3", "plugin-v3", "v3")]:
    with tempfile.TemporaryDirectory() as tmp:
        generate(Path(tmp), contract, world, Path("javascript") / directory,
                 Path("wormation_plugin_sdk") / directory)
