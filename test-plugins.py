"""Build disposable checkouts of the pinned host and templates with local artifacts."""
import json
import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path


def run(root, *args, **env):
    subprocess.run(args, cwd=root, env={**os.environ, **env}, check=True)


def check_extended(template, server):
    """Run only against a candidate host, never the pinned legacy baseline."""
    manifest = template / "clock.toml"
    policy = """id = "clock"
version = "1.0.0"
protocol = "0.3.0"
kinds = ["example.clock"]
[execution."example.clock"]
automatic_retry = false
requires = ["clock"]
"""
    rust = template.name == "plugin-hello-rust"
    if rust:
        policy = policy.replace('["clock"]', '["clock", "expressions", "batch"]')
    manifest.write_text(policy.replace("false", "true"))
    pack = [server, "plugin", "pack", "--manifest", manifest, "--component",
            "plugin.wasm", "--output", "clock.wormation-plugin"]
    rejected = subprocess.run(pack, cwd=template, capture_output=True, text=True)
    if not rejected.returncode or "execution policies" not in rejected.stderr:
        raise SystemExit(f"Retry policy mismatch was not rejected: {rejected}")
    manifest.write_text(policy)
    run(template, *pack)
    (template / "clock-items.json").write_text('[{"value":7},{"value":false}]')
    before = time.time_ns() // 1_000_000
    result = subprocess.check_output(
        [server, "plugin", "test", "clock.wormation-plugin", "--items", "clock-items.json"],
        cwd=template, text=True)
    after = time.time_ns() // 1_000_000
    rows = json.loads(result[result.index("{\n"):])["main"]
    if len(rows) != 2 or any(not before <= row["ms"] <= after for row in rows):
        raise SystemExit("Expected one execution timestamp per item")
    if rust and (rows[0]["value"] != 7 or rows[1]["value"] is not False):
        raise SystemExit("Incorrect typed per-item render")
    print(f"Verified {template.name} policy rejection and execution clock", flush=True)


def check_public(template, server):
    """A download-only kind can ask for a picker without general HTTP."""
    shutil.copyfile(fixtures / "public.rs", template / "src/lib.rs")
    run(template, "sh", "build.sh")
    manifest = template / "public.toml"
    policy = """id = "public"
version = "1.0.0"
protocol = "0.3.0"
kinds = ["test.public"]
hosts = ["feeds.example"]
[execution."test.public"]
automatic_retry = false
requires = ["binary-download", "choices:id"]
"""
    pack = [server, "plugin", "pack", "--manifest", manifest, "--component",
            "plugin.wasm", "--output", "public.wormation-plugin"]
    for invalid, error in [
        (policy.replace("feeds.example", "other.example"), "fixed host"),
        (policy.replace(', "choices:id"', ''), "execution policies"),
    ]:
        manifest.write_text(invalid)
        rejected = subprocess.run(pack, cwd=template, text=True, capture_output=True)
        if not rejected.returncode or error not in rejected.stderr:
            raise SystemExit(f"Unexpected public lookup validation: {rejected}")
    manifest.write_text(policy)
    run(template, *pack)
    print("Verified public lookup host and independent grant", flush=True)


def toml(value):
    """Render JSON-like data as an inline TOML value."""
    if isinstance(value, dict):
        return "{" + ", ".join(f"{key} = {toml(v)}" for key, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ", ".join(map(toml, value)) + "]"
    return json.dumps(value)


def check_oauth1(template, server):
    """The host accepts the generated OAuth 1.0a type and a lookup shared with a second type."""
    shutil.copyfile(fixtures / "oauth1.rs", template / "src/lib.rs")
    run(template, "sh", "build.sh")
    fragment = json.loads((fixtures.parent / "forms.json").read_text())["oauth1"][1]["expected"]
    kinds = fragment["credential_bindings"][0]["kinds"]
    token = {"id": "token", "label": "Shop token", "service_url": {"path": True},
             "fields": [{"name": "token", "label": "Access token", "secret": True}],
             "auth": {"kind": "bearer", "token": "token"}}
    types = "credential_types = " + toml([token, *fragment["credential_types"]])
    bindings = "credential_bindings = " + toml(
        [{"type": "token", "kinds": kinds, "required": False}, *fragment["credential_bindings"]])
    manifest = template / "oauth1.toml"
    policy = f"""id = "signed"
version = "1.0.0"
protocol = "0.3.0"
kinds = {toml(kinds)}
hosts_from_credentials = true
{types}
{bindings}
[execution."{kinds[0]}"]
automatic_retry = false
requires = ["http", "choices:products"]
"""
    pack = [server, "plugin", "pack", "--manifest", manifest, "--component",
            "plugin.wasm", "--output", "oauth1.wormation-plugin"]
    for old, new in [
        ('value = "HMAC-SHA1"', 'value = "PLAINTEXT"'),
        ('token_secret = "token_secret"', 'token_secret = "access_token"'),
        ('type = "token"', 'type = "missing"'),
        (', "choices:products"', ''),
    ]:
        assert old in policy
        manifest.write_text(policy.replace(old, new))
        rejected = subprocess.run(pack, cwd=template, text=True, capture_output=True)
        if not rejected.returncode:
            raise SystemExit(f"Host accepted an invalid OAuth 1.0a manifest: {new or old}")
        print(f"Rejected {new or 'missing grant'}: {rejected.stderr.strip()}", flush=True)
    manifest.write_text(policy)
    run(template, *pack)
    print("Verified OAuth 1.0a type and shared lookup", flush=True)


def check_protected(template, server, language, env):
    """Prove that the distributed 0.3 bindings preserve the protected profile."""
    rust = language == "rust"
    entry = {"rust": "src/lib.rs", "javascript": "clock.js", "python": "clock.py"}[language]
    source = template / entry
    shutil.copyfile(fixtures / ("protected" + source.suffix), source)
    run(template, "sh", "build.sh", *([] if rust else ["clock"]), **env)
    component = template / ("plugin.wasm" if rust else "clock.wasm")
    manifest = template / "protected.toml"
    bundle = template / "protected.wormation-plugin"
    policy = """id = "protected"
version = "1.0.0"
protocol = "0.3.0"
kinds = ["test.secret"]
hosts = ["git.example"]
http_credential = true
[execution."test.secret"]
automatic_retry = false
requires = ["http", "required-http-credential", "protected-input"]
"""
    pack = [server, "plugin", "pack", "--manifest", manifest, "--component", component, "--output", bundle]
    manifest.write_text(policy.replace(', "protected-input"', ''))
    rejected = subprocess.run(pack, cwd=template, text=True, capture_output=True)
    if not rejected.returncode or "execution policies" not in rejected.stderr:
        raise SystemExit("Missing protected grant accepted or wrong rejection")
    manifest.write_text(policy)
    run(template, *pack)
    if destination := os.getenv("WORMATION_PROTECTED_OUTPUT"):
        shutil.copyfile(bundle, Path(destination) / f"{language}.wormation-plugin")
    print(f"Verified {language} protected input policy", flush=True)


dist = Path("dist").resolve()
fixtures = Path("fixtures/v3").resolve()
forms = Path("fixtures/forms").resolve()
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

        # Exercise the migration before the templates can pin this SDK release.
        # Keep the original smoke test above to cover hand-written forms too.
        run(template, "git", "apply", forms / f"{template.name}.patch")
        if language == "rust":
            rust.write_text(manifest.replace('["guest"]', '["guest", "forms"]'))
        (template / "plugin.wasm").unlink()
        run(template, "sh", "build.sh", **env)
        run(template, "python3", "check.py", WORMATION_SERVER=server)
        print(f"Verified {template.name} forms", flush=True)

        # Reuse the pinned template toolchains, but switch only the disposable
        # checkout to the extended entry points in the packaged candidate.
        component = template / "plugin.wasm"
        component.unlink()
        if language == "rust":
            rust.write_text(manifest.replace('["guest"]', '["guest-v3"]'))
            shutil.copyfile(fixtures / "guest.rs", template / "src/lib.rs")
            run(template, "sh", "build.sh", **env)
        else:
            run(template, "sh", "build.sh", "clock", **env)
            (template / "clock.wasm").rename(component)
        run(template, "wasm-tools", "validate", component)
        wit = subprocess.check_output(["wasm-tools", "component", "wit", component], text=True)
        if "export wormation:node/node@0.3.0" not in wit or "import wormation:node/host@0.3.0" not in wit:
            raise SystemExit(f"Wrong extended component contract: {language}")
        print(f"Verified {language} 0.3.0 component", flush=True)
        if os.getenv("WORMATION_TEST_V3") == "1" or release["extensions"]["wit-v3"]["server"]:
            check_extended(template, server)
            entry = {"rust": "src/lib.rs", "javascript": "clock.js", "python": "clock.py"}[language]
            source = template / entry
            shutil.copyfile(fixtures / ("metadata" + source.suffix), source)
            run(template, "sh", "build.sh", *([] if language == "rust" else ["clock"]), **env)
            guest = template / ("plugin.wasm" if language == "rust" else "clock.wasm")
            run(template, "python3", fixtures / "check_metadata.py", server, guest)
            check_protected(template, server, language, env)
            if language == "rust":
                rust.write_text(manifest.replace('["guest"]', '["guest-v3", "forms"]'))
                check_public(template, server)
                check_oauth1(template, server)
