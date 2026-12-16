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
