"""Build disposable checkouts of the pinned host and templates with local artifacts."""
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path


def run(root, *args, **env):
    subprocess.run(args, cwd=root, env={**os.environ, **env}, check=True)


dist = Path("dist").resolve()
fixtures = Path("fixtures/v3").resolve()
release = json.loads((dist / "release.json").read_text())
version = release["version"]
with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    for repo, rev in release["repositories"].items():
        if repo == "wormation" and os.getenv("WORMATION_SERVER"):
            continue
        checkout = root / repo
        run(root, "git", "init", "-q", repo)
        run(checkout, "git", "fetch", "--depth=1", f"https://github.com/wormation/{repo}.git", rev)
        run(checkout, "git", "checkout", "--detach", "FETCH_HEAD")
    crate = f"wormation-plugin-sdk-{version}"
    run(root, "tar", "xzf", dist / f"{crate}.crate")
    if os.getenv("WORMATION_SERVER"):
        server = Path(os.environ["WORMATION_SERVER"]).resolve(strict=True)
    else:
        host = root / "wormation"
        cargo = host / "Cargo.toml"
        updated, changed = re.subn(
            r"(?m)^wormation-plugin-sdk = .+$",
            f'wormation-plugin-sdk = {{ path = "../{crate}" }}',
            cargo.read_text(),
        )
        if changed != 1:
            raise SystemExit("Cannot substitute the host SDK")
        cargo.write_text(updated)
        run(host, "cargo", "build", "-p", "wormation-server")
        server = host / "target/debug/wormation-server"
    rust = root / "plugin-hello-rust/Cargo.toml"
    manifest, changed = re.subn(
        r"(?m)^wormation-plugin-sdk = .+$",
        f'wormation-plugin-sdk = {{ path = "../{crate}", features = ["guest"] }}',
        rust.read_text(),
    )
    if changed != 1:
        raise SystemExit("Cannot substitute the local Rust SDK")
    rust.write_text(manifest)
    for language, env in [
        ("rust", {}),
        ("javascript", {"SDK_TARBALL": dist / f"{crate}.tgz"}),
        ("python", {"SDK_WHEEL": dist / f"wormation_plugin_sdk-{version}-py3-none-any.whl"}),
    ]:
        template = root / f"plugin-hello-{language}"
        run(template, "sh", "build.sh", **env)
        run(template, "python3", "check.py", WORMATION_SERVER=server)

        # Reuse the pinned template toolchains, but switch only the disposable
        # checkout to the extended entry points in the packaged candidate.
        if language == "rust":
            rust.write_text(manifest.replace('["guest"]', '["guest-v3"]'))
            shutil.copyfile(fixtures / "guest.rs", template / "src/lib.rs")
        else:
            js = language == "javascript"
            source = "guest.js" if js else "guest.py"
            shutil.copyfile(fixtures / source, template / source)
            script = template / ("build.sh" if js else "build.py")
            text = script.read_text()
            if js:
                text = text.replace("witPath", "witV3Path").replace(
                    "--world-name plugin ", "--world-name plugin-v3 ")
            else:
                text = text.replace("sdk.wit_path()", "sdk.wit_v3_path()").replace(
                    '"-w", "plugin"', '"-w", "plugin-v3"')
            script.write_text(text)
            (template / "sdk-wit.sha256").write_text(release["extensions"]["wit-v3"]["sha256"])
        component = template / "plugin.wasm"
        component.unlink()
        run(template, "sh", "build.sh", **env)
        run(template, "wasm-tools", "validate", component)
        wit = subprocess.check_output(["wasm-tools", "component", "wit", component], text=True)
        if "export wormation:node/node@0.3.0" not in wit or "import wormation:node/host@0.3.0" not in wit:
            raise SystemExit(f"Wrong extended component contract: {language}")
        print(f"Verified {language} 0.3.0 component", flush=True)
