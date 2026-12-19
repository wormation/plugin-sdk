# Form migrations for SDK 0.3.0

These source patches let us build the new forms against the candidate
packages while the plugins still pin released versions. The existing
`manifest.toml` files remain authoritative. `test-plugins.py` applies the
three Hello patches to disposable copies of the templates in `compatibility.json`.

| Checkout | Source | Rust features |
|---|---|---|
| `plugin-hello-rust` | `src/lib.rs` | `guest`, `forms` |
| `plugin-hello-javascript` | `guest.js` | |
| `plugin-hello-python` | `guest.py` | |
| `plugin-adobe-commerce` | `src/schema.rs` | `guest`, `forms` |
| `plugin-gitlab` | `src/catalog.rs` | `guest-v3`, `forms` |

For local checks, run `git apply /path/to/fixtures/forms/<checkout>.patch`
in a disposable checkout. Point the Rust SDK dependency at the unpacked
crate with the features above, then run `cargo update -p wormation-plugin-sdk`.
JavaScript and Python accept `SDK_TARBALL` and `SDK_WHEEL` in `build.sh`.
Use the same `WORMATION_SERVER` for every check.

After `verify.py`, run `python3 -I fixtures/forms/check-manifests.py ../_plugins`
from the SDK root. It loads the packaged wheel and compares the generated
types, secret flags, authentication roles and bindings with the pilot manifests.

Run `sh build.sh` and `python3 check.py` for each Hello. For Commerce,
run `cargo test --locked --workspace`, `just validate` and
`sh fixtures/build-shared.sh`. For GitLab, run `cargo test --locked`,
`sh build.sh`, then pack `plugin.wasm` and run `python3 -B parity.py --bundle PATH`.
Compare the installed descriptors with the existing versions. Commerce
retains its expression-capable operation selector; GitLab uses fixed operations.
The Commerce catalogue approaches the 32 KiB limit. Its native test runs
`forms::schema` so `descriptors()` builds and serializes the form only once
within the host's WebAssembly fuel allowance.

After verifying all three registry installs, apply the same patches together
with the exact registry pins and updated lockfiles in each consumer. When the
compatibility revisions include the new forms, remove the corresponding
patch and the extra build, retaining `forms` in the Rust template substitution.
