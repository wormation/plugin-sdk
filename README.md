# Wormation plugin SDK

One `wit/node.wit` defines the `plugin` world for Rust, JavaScript and Python.
The 0.1.0 candidate targets `wormation:node@0.2.0` on Wormation 0.26.0.
The host also reads old `rustmation:node@0.2.0` components. Build new guests
with the current namespace. SDK, host and installed plugin versions are distinct.

## Install after publication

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

## Maintain and release

Use Rust 1.99.0 (including `wasm32-unknown-unknown`), wasm-tools 1.264.0,
Node 26, Python 3.11+ and uv. Edit only `wit/node.wit`, then run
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

1. Configure a narrowly scoped `CARGO_REGISTRY_TOKEN` for crates.io.
2. For the first npm release, set `NPM_TOKEN` in the `npm` environment to a
   short-lived **stage-only** token scoped to `@wormation`. With this secret
   the job stages the tarball; success does not mean it is public. Inspect
   `npm stage list @wormation/plugin-sdk`, download the candidate with
   `npm stage download <stage-id>` and compare its SHA-256 to `release.json`.
   Approve with `npm stage approve <stage-id>` using 2FA. Revoke the token,
   delete the secret and configure trusted publishing before the next release.
3. Configure the PyPI pending trusted publisher for `wormation-plugin-sdk`.
   Both trusted publishers use owner `wormation`, repository `plugin-sdk`,
   workflow `release.yml` and the matching environment above.

Set repository variable `SDK_PUBLISH_READY=true` only when all three are ready.
Set the same version in Cargo.toml, Cargo.lock, package.json and pyproject.toml,
then push the matching protected `vX.Y.Z` tag. Check the three registry jobs
and compare uploaded hashes with the run's manifest. For a partial release
rerun only failed jobs after verifying existing uploads. Never replace a
published file; use a new version for corrections. Test each install above
in an empty project before updating the templates, server and support matrix.
