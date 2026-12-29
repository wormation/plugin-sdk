"""Compare the packaged helpers with the pilot manifests before packing WASM."""
import json
import sys
import tomllib
from pathlib import Path


def check_node(forms, manifest):
    generated = {"credential_types": [], "credential_bindings": []}
    for definition in manifest["credential_types"]:
        binding, = [b for b in manifest["credential_bindings"] if b["type"] == definition["id"]]
        auth = definition["auth"]
        spec = {key: value for key, value in definition.items() if key not in ("auth", "fields")}
        spec.update(kind=auth["kind"], kinds=binding["kinds"], fields={}, public_fields=[])
        for key in ("token_url", "token_path", "scope"):
            if key in auth:
                spec[key] = auth[key]
        for field in definition["fields"]:
            metadata = {k: v for k, v in field.items() if k != "secret"}
            role = next((k for k in ("token", "client_id", "client_secret", "consumer_key", "consumer_secret",
                                       "token_secret", "signature_method") if auth.get(k) == field["name"]), None)
            if role:
                spec["fields"][role] = metadata
            else:
                spec["public_fields"].append(metadata)
        fragment = forms.connection(spec)
        for key, value in generated.items():
            value.extend(fragment[key])
    if generated != {key: manifest[key] for key in generated}:
        raise SystemExit(f"Credential type or binding drift: {manifest['id']}")


if __name__ == "__main__":
    root = Path(sys.argv[1])
    version = json.loads(Path("dist/release.json").read_text())["version"]
    wheel = Path(f"dist/wormation_plugin_sdk-{version}-py3-none-any.whl").resolve(strict=True)
    sys.path.insert(0, str(wheel))
    from wormation_plugin_sdk import forms

    for name in ("plugin-adobe-commerce", "plugin-gitlab"):
        check_node(forms, tomllib.loads((root / name / "manifest.toml").read_text()))
    commerce = tomllib.loads((root / "plugin-adobe-commerce/fixtures/commerce.toml").read_text())
    shared = forms.provider({"pin": commerce["requires_provider"], "types": ["paas", "saas"],
                             "kinds": commerce["kinds"]})
    if shared != {key: commerce[key] for key in shared}:
        raise SystemExit("Shared provider binding drift")
    print(f"SDK {version}: Commerce, GitLab and shared provider manifests matched")
