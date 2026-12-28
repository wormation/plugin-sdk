"""Verify the publication payloads and write their compatibility manifest."""
import hashlib
import json
import re
import subprocess
import sys
import tarfile
import tomllib
import zipfile
from pathlib import Path


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def verify():
    info = json.loads(Path("compatibility.json").read_text())
    rust = tomllib.loads(Path("Cargo.toml").read_text())["package"]
    py = tomllib.loads(Path("pyproject.toml").read_text())["project"]
    js = json.loads(Path("package.json").read_text())
    version = rust["version"]
    require(re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", version)
            and version == js["version"] == py["version"], "SDK versions must match")
    if len(sys.argv) > 1:
        require(sys.argv[1] == f"v{version}", "Tag does not match SDK version")
    require(rust["name"] == py["name"] == "wormation-plugin-sdk"
            and js["name"] == "@wormation/plugin-sdk", "Unexpected registry name")
    contracts = {}
    for folder, spec in {"wit": info, **info["extensions"]}.items():
        file = f"{folder}/node.wit"
        wit = Path(file).read_bytes()
        require(hashlib.sha256(wit).hexdigest() == spec["sha256"]
                and wit.startswith(f'package {spec["wit"]};'.encode())
                and f'world {spec["world"]} {{'.encode() in wit, f"Unexpected contract: {file}")
        if len(sys.argv) > 1:
            require(spec["server"], f"Missing verified host for {file}")
            if folder == "wit-v3":
                require(spec["server"] == info["repositories"]["wormation"]
                        and re.fullmatch("[0-9a-f]{40}", spec["server"]),
                        "Extended host must match the pinned interoperability checkout")
        contracts[file] = wit
    info["version"] = version
    info["revision"] = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    info["packages"] = {"crates.io": rust["name"], "npm": js["name"], "PyPI": py["name"]}
    info["files"] = {}
    dist = Path("dist")
    paths = {
        f"wormation-plugin-sdk-{version}.crate": f"wormation-plugin-sdk-{version}",
        f"wormation-plugin-sdk-{version}.tgz": "package",
        f"wormation_plugin_sdk-{version}.tar.gz": f"wormation_plugin_sdk-{version}",
        f"wormation_plugin_sdk-{version}-py3-none-any.whl": "wormation_plugin_sdk",
    }
    for name, prefix in paths.items():
        path = dist / name
        expected = contracts.copy()
        if name.endswith(".crate"):
            helpers = ["src/lib.rs", "src/forms.rs", "src/forms/connections.rs", "src/forms/lookup_schema.rs"]
        elif name.endswith(".tgz"):
            helpers = ["javascript/forms.js", "javascript/v3/metadata.js", "javascript/v3/metadata.d.ts"]
        else:
            helpers = ["wormation_plugin_sdk/forms.py", "wormation_plugin_sdk/v3/metadata.py"]
        for helper in helpers:
            entry = helper.removeprefix("wormation_plugin_sdk/") if name.endswith(".whl") else helper
            expected[entry] = Path(helper).read_bytes()
        if name.endswith(".whl"):
            with zipfile.ZipFile(path) as archive:
                actual = {f: archive.read(f"{prefix}/{f}") for f in expected}
        else:
            with tarfile.open(path) as archive:
                actual = {f: archive.extractfile(f"{prefix}/{f}").read() for f in expected}
                if name.endswith(".crate"):
                    vcs = json.load(archive.extractfile(f"{prefix}/.cargo_vcs_info.json"))
                    require(vcs["git"]["sha1"] == info["revision"]
                            and not vcs["git"].get("dirty"), "Stale or dirty crate")
        require(actual == expected, f"Contract or forms source drift in {name}")
        info["files"][name] = hashlib.sha256(path.read_bytes()).hexdigest()
    (dist / "release.json").write_text(json.dumps(info, indent=2) + "\n")


if __name__ == "__main__":
    verify()
