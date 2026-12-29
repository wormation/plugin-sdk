# Wormation plugin SDK

Build Wormation workflow nodes as WebAssembly components in Rust, JavaScript or
Python. This repository publishes the WIT contract and the language packages
your plugin depends on:

| Language | Package | Install |
| --- | --- | --- |
| Rust | [`wormation-plugin-sdk`](https://crates.io/crates/wormation-plugin-sdk) | `cargo add wormation-plugin-sdk --features guest` |
| JavaScript | [`@wormation/plugin-sdk`](https://www.npmjs.com/package/@wormation/plugin-sdk) | `npm install @wormation/plugin-sdk` |
| Python | [`wormation-plugin-sdk`](https://pypi.org/project/wormation-plugin-sdk/) | `python -m pip install wormation-plugin-sdk` |

SDK 0.13.0 adds [OAuth 1.0a connections](#reusable-forms) and [shared lookups](#optional-remote-choices) in all three languages. Both WIT contracts
are unchanged from [SDK 0.2.0](https://github.com/wormation/plugin-sdk/tree/v0.2.0).
The default `wormation:node@0.2.0` contract (`plugin` world in `wit/node.wit`)
works with Wormation 0.26 and later.

## Developing plugins

The full plugin developer documentation is at
**[docs.wormation.com](https://docs.wormation.com)**; start with the
[plugin guide](https://docs.wormation.com/wormation/latest/plugins.html). This README only covers
setting up a project with the SDK.

### Start a new plugin project

Start from the template for your language instead of an empty project. Each
template is already wired to the SDK, builds a working component and contains
a `check.py` that runs it against a Wormation server.

| Language | Template |
| --- | --- |
| Rust | [wormation/plugin-hello-rust](https://github.com/wormation/plugin-hello-rust) |
| JavaScript | [wormation/plugin-hello-javascript](https://github.com/wormation/plugin-hello-javascript) |
| Python | [wormation/plugin-hello-python](https://github.com/wormation/plugin-hello-python) |

```sh
git clone https://github.com/wormation/plugin-hello-rust my-plugin
cd my-plugin
# rename the plugin, implement your node, then build and test it:
python3 check.py
```

See each template's README for its build command and prerequisites.

### Develop with AI coding agents

[wormation/agent-skills](https://github.com/wormation/agent-skills) provides
[Agent Skills](https://agentskills.io/) that teach coding agents to build, test
and package Wormation plugins:

| Skill | Helps with |
| --- | --- |
| `wormation-plugin-development` | Creating and testing nodes in Rust, JavaScript or Python |
| `wormation-plugin-forms` | Designing node configuration forms |
| `wormation-plugin-packaging` | Building and testing `.wormation-plugin` bundles |

In Claude Code, install all three as one plugin:

```text
/plugin marketplace add wormation/agent-skills
/plugin install plugin-tools@wormation
```

For other agents, or to pick individual skills, run
`npx skills add wormation/agent-skills` in your plugin project.

### Add the SDK to an existing project

**Rust**

- `cargo add wormation-plugin-sdk --features guest`
- Use `wormation_plugin_sdk::guest` and export your node with `guest::export!`.
- Host build scripts can use `wormation_plugin_sdk::WIT_PATH` without enabling
  any features.

**JavaScript**

- `npm install @wormation/plugin-sdk`
- In the guest, import `log` and `httpFetch` from `@wormation/plugin-sdk`.
- In Node build scripts, resolve `witPath` from `@wormation/plugin-sdk/build`.
- Bundle with `wormation:*` marked as external, then componentize:

  ```sh
  jco componentize bundle.js --wit "$wit" --world-name plugin --disable all -o plugin.wasm
  ```

**Python**

- `python -m pip install wormation-plugin-sdk`
- In the component: `from wormation_plugin_sdk.guest import node, host, types, Err`.
- In the build environment, call `wormation_plugin_sdk.wit_path()` and pass it
  to componentize-py with `-d`, `-w plugin`, `--stub-wasi` and the installed
  package's parent directory via `componentize -p`.
- Add the package's `stubs/` directory to your editor's search path only, not
  to the build.

### Execution metadata

On Wormation 0.73.0+ with protocol 0.3, set `executionMetadata: true`
at the top level of the config schema. Declare `expressions` in the descriptor
and `requires = ["expressions", "execution-metadata"]` in the manifest alongside
any other requirements. Use an input source in the current window:

| Language | Helper | Admin UI origin |
|---|---|---|
| Rust | `wormation_plugin_sdk::guest_v3::execution_metadata(&origin)?` | `admin_ui_url: Option<String>` |
| JavaScript | `executionMetadata(origin)` from `@wormation/plugin-sdk/v3/metadata` | `adminUiUrl` |
| Python | `execution_metadata(origin)` from `wormation_plugin_sdk.v3.metadata` | `["adminUiUrl"]` |

These call `render("$execution", origin)` and decode JSON. The public origin
comes from the worker's `WORMATION_PUBLIC_BASE_URL` and has no trailing slash.
If it is null, skip link generation or report a configuration error. The
other fields are `manual` (boolean) and `timezone` (IANA name). The execution
context already includes the run and node IDs. Links require sign-in.
Upgrade packers, servers and workers before deploying a package that opts in.

### Reusable forms

Use the optional Rust `forms` feature, `@wormation/plugin-sdk/forms` or
`from wormation_plugin_sdk import forms`. These modules work with both WIT
worlds. They also run in a build script without a guest or worker.
In JavaScript and Python, build and serialize static forms at module scope.
Return the resulting string from `descriptors()` so repeated validation
doesn't consume the host's WebAssembly fuel allowance.
For large Rust catalogues, validate the full schema in a native test before
packing. See the [pilot migrations](fixtures/forms/README.md).

```js
import * as f from "@wormation/plugin-sdk/forms";
const configSchema = JSON.stringify(f.schema({ fields: [
  f.operation([f.option("list", "List"), f.option("create", "Create")], { default: "list" }),
  f.identifier("project", "Project"),
  f.templates(f.queryParameters("query")),
  f.when(f.payload("body"), "operation", ["create"]),
  ...f.paging([f.number("limit", "Page size", { default: 10 })], ["list"]),
]}));
```

In Rust use `Field::query_parameters("query").templates().render()` and
`schema(json!({"fields": fields}))?`. In Python use
`forms.templates(forms.query_parameters("query"))` and serialize the result
of `forms.schema({"fields": fields})` with `ensure_ascii=False, separators=(",", ":")`.
The [Rust](tests/forms.rs), [JavaScript](tests/forms.mjs) and
[Python](tests/test_forms.py) examples share [expected JSON](fixtures/forms.json).

Use `connection` or `provider` at build time for the matching manifest
fragments. Declare the host policy in the manifest. Pass field metadata only;
users supply secrets in Credentials. See the TOML examples for a
[bearer credential](fixtures/forms.toml) and a [shared provider](fixtures/provider.toml).
The helpers check field names, roles and metadata. Always run `plugin pack`
to check the complete manifest, including URLs, allowed headers and hosts.
Hand-written fields and manifests remain supported.

**Tokens from the service itself (SDK 0.9.0, Wormation 0.70+).** For
`oauth2_client_credentials`, use `token_path` instead of `token_url` if each
installation of a service issues its own tokens. The worker appends the path to
the account's Service URL. This needs `service_url` and no fixed `origin`.
Upgrade the packer, verifier, server and all workers first.

**OAuth 1.0a (SDK 0.13.0, Wormation 0.78+).** Use `kind: "oauth1"` in
`connection` for services that issue a consumer key, consumer secret, access
token and token secret. The worker signs each request; the guest sees neither
the secrets nor the signature. Rename or relabel the roles `consumer_key`,
`consumer_secret`, `token` and `token_secret` in `fields`. Users pick the
signature method in an extra public field. It offers only HMAC-SHA256 by default.
To allow HMAC-SHA1 for older services, list both:

```js
f.connection({
  kind: "oauth1", id: "integration", label: "Shop integration", kinds: ["shop.orders"],
  service_url: { label: "Shop URL", path: true },
  fields: { signature_method: { options: [
    f.option("HMAC-SHA256", "HMAC-SHA256 (recommended)"),
    f.option("HMAC-SHA1", "HMAC-SHA1 (older services)"),
  ] } },
});
```

This kind allows up to seven `public_fields`. Upgrade the packer, verifier,
server and all workers first. See [request signing](https://docs.wormation.com/wormation/next/development/plugin-auth.html#oauth1).

### Search and filter choices (0.4.0)

Use Wormation 0.53.0 or later for dependent choices, approved worker
lookups, protected HTTP profiles and multipart or raw binary uploads.
Upgrade the packer, server, workers and editor before enabling these features.

Use `Field::searchable()` in Rust or `searchable(field)` in JavaScript and
Python. Search matches words in labels, values and up to eight aliases
(64 UTF-8 bytes each). Filtering happens locally in the editor.

For [choices filtered by Resource](fixtures/choices.json), declare the
literal parent select first. Use `dependent_option` (`dependentOption` in
JavaScript) for each child option. Supply its allowed parent values and
aliases. Apply `.depends_on("resource")` in Rust, `dependsOn(field, "resource")`
in JavaScript or `depends_on(field, "resource")` in Python. Use stable
string values and no expression selectors. Use a read operation for a
default only when it matches the parent default. Disable unavailable options
with `disabled: true`.

Search alone can fall back to a plain select. Dependent options require
protocol 0.3.0 and `dependent-choices` in that kind's manifest `requires`
on a compatible packer, server and worker. Neither WIT contract changes.

### Optional remote choices

**Shared lookups (SDK 0.13.0, Wormation 0.78+).** A scoped route can serve
2 to 16 connection types that use the same path, for example
`connection: ["paas", "oauth1"]`. Bind every listed type to the kind. The route
is approved once and counts once toward the limit of 16. Routes for the same
field that share a type need disjoint `when` values. Upgrade the packer,
verifier, server, editor and all workers first.

**Column mapping (SDK 0.12.0, Wormation 0.77+).** A declared lookup can target a `keyValue`
field with `widget: "columnMapping"`, `expression: true` and
`templateKeyValues: true`. Return unique header names in column order. A query
parameter `{"a1Header":"tab"}` quotes the literal `tab` parent and selects
row 1. Upgrade the packer, server, workers and editor together before use.

**Public lookups (SDK 0.10.0, Wormation 0.71+).** On an unbound kind, set `publicHost`
to a fixed manifest DNS host on every declaration. Use `items: "/data"` and
`mapValues: true` for a keyed object or omit `mapValues` for arrays.
Request `choices:<field>` per route. Public choices use no connection,
paging or remote search. The default 2 MiB limit can be raised to 10 only
on a public map with `bodyMiB: 10` and `httpBodyMiB: 10` on the form.
See the [shared examples](fixtures/declared-lookups.json).

| Declaration | Workflow capability | Worker response limit | Compatibility |
|---|---|---|---|
| Bound connection | `http` | 2 MiB | Wormation 0.62+, SDK 0.6+ |
| Fixed public host | None for the picker | 2 MiB | Wormation 0.71+, SDK 0.10+ |
| Large public map | Batched `http` with `http-body-10m` | 10 MiB per opted-in route | Same as fixed public host |

Use protocol 0.3.0. Upgrade the packer, independent verifier, server, editor
and all workers to Wormation 0.71.0+ before using public declarations.
With SDK 0.9.0, write the JSON directly and validate it with the new packer.

**Four parents (SDK 0.8.0, Wormation 0.68+).** A declared GET may use
four distinct earlier fields, for example owner, repository, pull request
and review. Count optional inputs and selectors too. Reusing the same
field counts once. Upgrade the packer, verifier, server, editor and all
workers first. Use up to three parents for compatibility with older hosts.

**Scoped routes (SDK 0.7.0, Wormation 0.67+ on server and all workers).**
Give each alternative its own lookup key and `choices:<key>` permission.
Set `target` to the earlier-defined string field being filled, `connection`
to a bound credential type ID and `when` to allowed values of preceding
selects. Alternatives must be disjoint. An optional preceding string `scope`
can replace a whole `{fieldName}` segment. Set `inherit` to the public
connection field used when blank; `/` omits the segment. Without that
segment or `inherit`, a nonblank override disables the lookup. See the
[paired examples](fixtures/declared-lookups.json). Parameter names may
include up to eight nonempty bracketed parts within 64 ASCII bytes. Each
route counts toward the limit of 16 per kind. Keep manual entry available.

**Connection-based lookups (SDK 0.6.0).** Use Wormation 0.62.0 or later on
the packer, server, editor and all workers. To add a read-only GET to an
existing string field, pass the form, field name and declaration
to `forms::with_lookup` (Rust), `withLookup` (JavaScript) or `with_lookup`
(Python). Each returns the checked form. See the [shared examples](fixtures/declared-lookups.json).
For example, `f.withLookup(form, "id", {path:"/entries", items:"", label:["/title"], value:"/id"})`
needs `http` and `choices:id` in the protocol 0.3.0 manifest. Bind an eligible
account and review each route in Manage capabilities. Keep manual input available.

**Built-in profiles.** Use `Field::lookup(profile, parent)` in Rust or `lookup(field, profile, parent)`
in JavaScript and Python. See [the shared fixture](fixtures/lookups.json).
The string field remains editable without a lookup grant. Use `repositories`
for a Forgejo `owner/repo` value, then `branches`, `labels` or `labelIds` with
the preceding repository field as `lookupParent`. `projects` reads the ID
from the example project's `values` collection. Root fields omit the parent.

On protocol 0.3.0 include `lookup:<profile>:<field>` in the execution policy,
appending `:<parent>` for dependent lookups. Each requires separate approval
on a compatible host. The worker selects the reviewed GET and projection.
No guest callback, custom endpoint or WIT change is involved.

### Versions and upgrades

- SDK, host and installed plugin versions are independent of each other.
  [`compatibility.json`](compatibility.json) records the contract, its digest
  and the tested server for each world.
- Build new plugins with the `wormation:` namespace. The host still loads
  older components built against `rustmation:node@0.2.0`.
- To upgrade, update the exact SDK dependency and your lockfile together,
  rebuild and run `python3 check.py` against the target server before
  releasing a new plugin version.

## Opt-in protocol 0.3.0

SDK 0.2.0 and later also ship `wit-v3/node.wit` (`plugin-v3` world).
This protocol requires Wormation 0.28 or later. Upgrade and drain workers
before activating it. Hosts on 0.26 and 0.27 support only the default API.
CI builds the Wormation revision recorded in `compatibility.json` and
tests both worlds in all three languages.

| Language | How to opt in |
| --- | --- |
| Rust | Enable feature `guest-v3`, import `guest_v3` and call `guest_v3::export_v3!(MyNode with_types_in guest_v3)`. Host builds use `WIT_V3_PATH`. |
| JavaScript | Import from `@wormation/plugin-sdk/v3`; use `witV3Path` from `@wormation/plugin-sdk/build` with `--world-name plugin-v3`. |
| Python | Import from `wormation_plugin_sdk.v3.guest`; use `wit_v3_path()` with `-w plugin-v3` and add only `v3/stubs` to the editor path. |

### Execution rules

- Declare the retry policy and required capabilities per kind.
- Only call host operations during execution.
- Supply the source port and original index on item outcomes. Execution stops
  on the first failure unless `collect-item-errors` is true.

### Batch mode

Declare `batch` for a node with a single `main` input that makes at most one
preflight request and one request per item.

- The host calls `execute` on the same instance for windows of up to 15 items.
- Use `batch.offset + local_index` for rendering and outcomes, and
  `batch.total` for preflight checks.
- Run the preflight only at offset zero and keep its result in instance memory.
  Empty input allows one preflight and no item requests.
- All windows share one deadline, fuel and output budget. The host rejects
  more than 1,024 items before invoking the guest.

### Protected HTTP fields

Use the [Rust](fixtures/v3/protected.rs), [JavaScript](fixtures/v3/protected.js)
or [Python](fixtures/v3/protected.py) example with the host revision in
`compatibility.json`. A dedicated 0.3.0 kind declares `protectedHttp` with a
reviewed profile, `fields: []`, `requiredHttpCredential: true`, HTTP only,
one `main` input and output and automatic retry disabled. The host supplies
the public target. Call `http-fetch` once per item with the exact public URL,
method, no headers and the profile's compact JSON body. For `updateRepoSecret`
send `{}`. Never take the secret from an item or project a raw response.

Set `http_credential = true`. Include `http`, `required-http-credential` and
the matching `protected-input`, `protected-capture` or `protected-consume`
operations in the manifest. Test with an installed package, an approved
target and a dedicated account. Capture accepts one item and requires a
fresh destination for each issuance. Reconcile uncertain outcomes before
retrying. The WIT contracts are unchanged.

On the pinned plan 314 host, scoped Forgejo actions use a `protectedHttp`
array of one to sixteen distinct actions from one reviewed group. The
worker supplies `action` and the public target for the selected binding.
Declare `protected-forgejo-v2` plus the exact grants for that group.
`protected-read` returns a completion marker to the guest; the worker emits
the approved fields and preserves empty collections and input lineage.
`protected-forgejo-sign` requires a dedicated actor and upgraded signing
workers. Supply the fixed public URL and method with no headers or body.
The worker constructs any activity and signs the final request. Test the
specific installed version with the operation revoked as well as approved.

### Binary transfers and approvals

- `binary-download` and `binary-upload` operate on run-local references, not
  guest file buffers. Return downloaded references as `binary` on an output
  item. Upload only an original item's `binary.id`, with its source port and
  index.
- Transfers need explicit per-kind grants and cannot use batch mode.
  Uploads must disable automatic retry.
- Wormation 0.73.0 removes `approval` and `signed-response`. Use
  [execution metadata](#execution-metadata) to send a review link before
  the built-in Approval node. Reviewers sign in to Wormation to decide.

#### Callback triggers

An installed node can start flows from a service's callback. Declare
`callbackTrigger` in the form and `requires = ["callback-trigger"]` in the
manifest. Leave the descriptor's `requires` empty. The host answers the callback,
filters events and starts the run; the guest then receives the event as `main`
input. The WIT contract is unchanged. In Rust, `forms::CallbackTrigger` builds the
declaration (0.5.0). In JavaScript and Python, add the
object to the form. It needs a Wormation release with plugin callback triggers.
See [callback triggers](https://docs.wormation.com/wormation/next/development/plugin-auth.html#callback-triggers).

#### Upload formats

Pass one of the [shared metadata objects](fixtures/uploads.json) as the last
argument to `upload` on a POST with no body or framing headers. Use
`metadata.to_string()` in Rust, `JSON.stringify(metadata)` in JavaScript or
`json.dumps(metadata)` in Python. Use the original `main` index and `binary.id`.
The worker supplies the boundary and length, streams up to 5,000,000 bytes
and returns at most 64 KiB. Check the destination after a lost reply.

The original untagged object sends `multipart/related` with `binary-upload`.
On hosts supporting plan 315, add `uploadFormats: ["form-data", "raw"]` to
the descriptor schema and `binary-upload-form-data`, `binary-upload-raw`
to the kind's manifest `requires` alongside `binary-upload`. Include only
formats you use. Each requires separate installation approval. A form sends
one named file with a quoted UTF-8 basename; raw sends only the bytes.
Older packers and workers reject the additional requirements.

## Maintaining the SDK

This section is for SDK maintainers, not plugin authors.

### Toolchain

Rust 1.99.0 (including `wasm32-unknown-unknown`), wasm-tools 1.264.0, Node 26,
Python 3.11+ and uv.

### Changing the contract

Edit the appropriate WIT source, then run `python3 generate.py` and review the
generated files. Commit the new digest and tested revisions in
`compatibility.json`. A breaking public API in any language requires a major
release; use minor for additions and patch for fixes. Review host
compatibility separately for any WIT change.

### Build and verify

```sh
cargo test --locked --features forms
node tests/forms.mjs
python3 -B -m unittest discover tests
cargo package --locked
uv build
npm pack --pack-destination dist
cp target/package/*.crate dist/
python3 verify.py
python3 test-plugins.py
```

The last step builds disposable copies of the pinned host and templates from
the packaged SDKs. It checks the original forms, the [candidate form
migrations](fixtures/forms/README.md) and both WIT worlds. It also checks
that a public picker on a download-only kind requires the declared host
and its own grant without requesting workflow HTTP, and that the host accepts a
generated OAuth 1.0a type with a shared lookup. Set
`WORMATION_SERVER` to test an existing binary instead.
The [metadata fixtures](fixtures/v3/) require Wormation 0.73.0 or later.
CI archives the four artifacts and `release.json` with source and WIT hashes.

### Release

Before tagging, protect `v*` tags and restrict the `crates-io`, `npm` and
`pypi` environments to protected release tags. Verify all names and rights.

Configure GitHub Actions trusted publishing on each registry with owner
`wormation`, repository `plugin-sdk`, workflow `release.yml` and the exact
environment below. The workflow uses short-lived OIDC credentials.

| Registry | Package | GitHub environment |
| --- | --- | --- |
| [crates.io](https://crates.io/crates/wormation-plugin-sdk) | `wormation-plugin-sdk` | `crates-io` |
| [npm](https://www.npmjs.com/package/@wormation/plugin-sdk) | `@wormation/plugin-sdk` | `npm` |
| [PyPI](https://pypi.org/project/wormation-plugin-sdk/) | `wormation-plugin-sdk` | `pypi` |

1. Set repository variable `SDK_PUBLISH_READY=true` only when all three are ready.
2. Set the same version in Cargo.toml, Cargo.lock, package.json and
   pyproject.toml, then push the matching protected `vX.Y.Z` tag.
3. Check the three registry jobs and compare uploaded hashes with the run's
   manifest. For a partial release, rerun only failed jobs after verifying
   existing uploads.
4. Never replace a published file; use a new version for corrections.
5. Test each install above in an empty project before updating the templates,
   server and support matrix.
