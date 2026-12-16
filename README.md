# Wormation plugin SDK

`wit/node.wit` defines the default `plugin` world for Rust, JavaScript and Python.
[SDK 0.1.1](https://github.com/wormation/plugin-sdk/releases/tag/v0.1.1)
uses the same `wormation:node@0.2.0` contract as 0.1.0 on Wormation 0.26.0.
The host also reads old `rustmation:node@0.2.0` components. Build new guests
with the current namespace. SDK, host and installed plugin versions are distinct.

## Install

- Rust: `cargo add wormation-plugin-sdk --features guest`. Use
  `wormation_plugin_sdk::guest` and `guest::export!`. Host build scripts can
  use `wormation_plugin_sdk::WIT_PATH` without enabling any features.
- JavaScript: `npm install @wormation/plugin-sdk`. Import `log` and `httpFetch`
  from `@wormation/plugin-sdk` in the guest. Resolve `witPath` from
  `@wormation/plugin-sdk/build` in Node. Bundle with `wormation:*` external,
  then use `jco componentize` with `--wit "$wit" --world-name plugin --disable all`.
- Python: `python -m pip install wormation-plugin-sdk`. Import
  `wormation_plugin_sdk` and call `wit_path()` in the build environment.
  In a component use `from wormation_plugin_sdk.guest import node, host, types, Err`.
  Pass the WIT directory with `-d`, `-w plugin` and the installed package parent
  with `componentize -p` to componentize-py, using `--stub-wasi`. Add the
  package's `stubs/` directory to the editor search path only.

See the [Rust](https://github.com/wormation/plugin-hello-rust),
[JavaScript](https://github.com/wormation/plugin-hello-javascript) and
[Python](https://github.com/wormation/plugin-hello-python) templates.
Upgrade the exact dependency and lockfile together, rebuild and run `python3 check.py`
against the intended server before releasing a new plugin version.

## Opt in to the 0.3.0 preview

SDK 0.2.0 adds `wit-v3/node.wit` (`plugin-v3` world) as an opt-in API.
The default world remains compatible with SDK 0.1.1. Released 0.26/0.27
hosts support the default API only. The extended `server` entry in
`compatibility.json` is the tested Wormation commit, not a released version.
CI builds that revision with the packaged crate and runs all three languages
against both worlds. Upgrade and drain workers before activating 0.3.0.

- Rust: enable `guest-v3`, import `guest_v3` and call
  `guest_v3::export_v3!(MyNode with_types_in guest_v3)`. Host builds use `WIT_V3_PATH`.
- JavaScript: import from `@wormation/plugin-sdk/v3` and use `witV3Path`
  from `@wormation/plugin-sdk/build` with `--world-name plugin-v3`.
- Python: import from `wormation_plugin_sdk.v3.guest`, use `wit_v3_path()`
  with `-w plugin-v3`, and select only `v3/stubs` for editor completion.

Declare retry policy and required capabilities per kind. Only use host
operations during execution. Supply source port and original index on item
outcomes; stop on the first failure unless `collect-item-errors` is true.

Declare `batch` for a single `main` input with at most one preflight and
one request per item. The host calls `execute` on the same instance for
windows of up to 15 items. Use `batch.offset + local_index` for rendering
and outcomes and `batch.total` for preflight checks. Empty input allows one
preflight and no item requests. Keep preflight results in instance memory; run preflight only at
offset zero. The execution shares one deadline, fuel and output budget.
The preview rejects more than 1,024 items before invoking the guest.

`binary-download` and `binary-upload` operate on run-local references, not
guest file buffers. Return downloaded references as `binary` on an output
item. Upload only an original item's `binary.id`, with its source port and
index. `approval` sends one notification for the configured Approval node;
put `{"$approval":"approve"}` and `{"$approval":"reject"}` in the JSON
payload as button ID placeholders. The host owns the signed callbacks.
Transfers and notifications need explicit per-kind grants and cannot use
batch mode. Uploads and notifications must disable automatic retry.

## Maintain and release

Use Rust 1.99.0 (including `wasm32-unknown-unknown`), wasm-tools 1.264.0,
Node 26, Python 3.11+ and uv. Edit the appropriate WIT source, then run
`python3 generate.py` and review the generated files. Commit the new digest
and tested revisions in `compatibility.json`. A breaking public API in any
language requires a major release; use minor for additions and patch for fixes.
Review host compatibility separately for any WIT change.

```sh
cargo package --locked
uv build
npm pack --pack-destination dist
cp target/package/*.crate dist/
python3 verify.py
python3 test-plugins.py
```

The last step builds disposable copies of the pinned host and templates from
the packaged SDKs. Set `WORMATION_SERVER` to test an existing binary instead.
CI archives the four artifacts and `release.json` with source and WIT hashes.

Before tagging, protect `v*` tags and restrict the `crates-io`, `npm` and
`pypi` environments to protected release tags. Verify all names and rights:

Configure GitHub Actions trusted publishing on each registry with owner
`wormation`, repository `plugin-sdk`, workflow `release.yml` and the exact
environment below. The workflow uses short-lived OIDC credentials.

| Registry | Package | GitHub environment |
| --- | --- | --- |
| [crates.io](https://crates.io/crates/wormation-plugin-sdk) | `wormation-plugin-sdk` | `crates-io` |
| [npm](https://www.npmjs.com/package/@wormation/plugin-sdk) | `@wormation/plugin-sdk` | `npm` |
| [PyPI](https://pypi.org/project/wormation-plugin-sdk/) | `wormation-plugin-sdk` | `pypi` |

Set repository variable `SDK_PUBLISH_READY=true` only when all three are ready.
Set the same version in Cargo.toml, Cargo.lock, package.json and pyproject.toml,
then push the matching protected `vX.Y.Z` tag. Check the three registry jobs
and compare uploaded hashes with the run's manifest. For a partial release
rerun only failed jobs after verifying existing uploads. Never replace a
published file; use a new version for corrections. Test each install above
in an empty project before updating the templates, server and support matrix.
