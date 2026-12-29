// Pure descriptor builders: usable in Node build scripts and component guests.
const input = type => (name, label, settings = {}) => ({ ...settings, name, label, type });
export const text = input("string");
export const multiline = input("text");
export const code = input("code");
export const number = input("number");
export const toggle = input("boolean");
export const pairs = input("keyValue");
export const option = (value, label) => ({ value, label });
export const dependentOption = (value, label, parents, aliases = []) =>
  ({ value, label, parents, ...(aliases.length ? { aliases } : {}) });
export const searchable = field => ({ ...field, searchable: true });
export const dependsOn = (field, parent) => ({ ...field, dependsOn: parent, runtimeExpression: false });
export const lookup = (field, lookup, parent) => ({
  ...field, lookup, ...(parent === undefined ? {} : { lookupParent: parent }),
});
export const select = (name, label, options, settings = {}) =>
  ({ ...settings, name, label, type: "select", options });
export const operation = (options, settings = {}) =>
  select("operation", settings.label ?? "Operation", options, { runtimeExpression: false, ...settings });
export const resource = (options, settings = {}) =>
  select("resource", settings.label ?? "Resource", options, { runtimeExpression: false, ...settings });
export const identifier = (name, label, settings = {}) => text(name, label, { required: true, ...settings });
export const payload = (name, settings = {}) => code(name, settings.label ?? "JSON payload", settings);
export const queryParameters = (name, settings = {}) => pairs(name, settings.label ?? "Query parameters", settings);
export const templates = field => ({
  ...field, expression: true, ...field.type === "keyValue" && { templateKeyValues: true },
});
export const when = (field, key, values) => ({ ...field, showIf: { ...field.showIf, [key]: values } });
export const paging = (fields, operations) => fields.map(f => when(f, "operation", operations));

const object = value => value !== null && typeof value === "object" && !Array.isArray(value);
const string = value => typeof value === "string";
const nonempty = value => string(value) && value.trim().length > 0;
const utf8Length = value => encodeURIComponent(value).replace(/%../g, ".").length;
const list = (values, valid) => Array.isArray(values) && values.length > 0 && values.every(valid);
const validName = name => string(name) && /^[a-z][a-z0-9_]{0,31}$/.test(name);
const reservedFields = new Set(["constructor", "prototype", "fingerprint", "origin", "header", "tls",
  "scope", "model", "host", "port", "database", "bucket", "accesstoken", "expiresat", "service_path"]);
const fieldName = name => validName(name) && !reservedFields.has(name);
function check(ok, path, reason) {
  if (!ok) throw new Error(`${path}: ${reason}`);
}

export function withLookup(form, field, declaration) {
  const routes = "lookups" in form ? form.lookups : {};
  check(object(routes) && !Object.prototype.hasOwnProperty.call(routes, field), "lookups", "invalid or duplicate declaration");
  return schema({ ...form, lookups: { ...routes, [field]: declaration } });
}

function validateLookups(form) {
  const routes = "lookups" in form ? form.lookups : {};
  check(object(routes) && (!("lookups" in form) || !("protectedHttp" in form))
    && Object.keys(routes).length + form.fields.filter(f => "lookup" in f).length <= 16,
    "lookups", "invalid form or too many lookups");
  const only = (o, keys) => object(o) && Object.keys(o).every(k => keys.includes(k));
  const key = s => string(s) && /^[a-zA-Z0-9_]{1,64}$/.test(s)
    && !["credential", "constructor", "prototype", "__proto__"].includes(s);
  // The componentizer's JS engine lacks Unicode property escapes.
  const literal = s => string(s) && !s.includes("{{") && !/[\x00-\x1f\x7f-\x9f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]/.test(s);
  const pointer = s => literal(s) && utf8Length(s) <= 256 && (!s || s.startsWith("/")) && !/~(?![01])/.test(s);
  // One type, or 2 to 16 distinct types that share the route.
  const connections = d => Array.isArray(d.connection) ? d.connection : [d.connection];
  const prior = [];
  for (const [name, d] of Object.entries(routes)) {
    const require = ok => check(ok, `lookups.${name}`, "invalid declaration, target or parent");
    const target = d?.target ?? name;
    const i = form.fields.findIndex(f => f.name === target);
    const field = form.fields[i];
    require(key(name) && (field?.type === "string" || (field?.type === "keyValue" &&
      field.widget === "columnMapping" && field.expression === true && field.templateKeyValues === true))
      && !("lookup" in field));
    require(only(d, ["path","query","search","page","items","within","label","value","detail","target","connection","when","scope","inherit","publicHost","mapValues","bodyMiB"])
      && pointer(d.items) && pointer(d.value) && (!("detail" in d) || pointer(d.detail))
      && list(d.label, pointer) && d.label.length <= 2 && string(d.path)
      && d.path.startsWith("/") && utf8Length(d.path) <= 256 && !d.path.includes(".."));
    if ("publicHost" in d) {
      require(literal(d.publicHost) && d.publicHost.length <= 253 && /\.[a-z]{2,63}$/.test(d.publicHost)
        && d.publicHost.split(".").every(s => /^[a-z0-9-]{1,63}$/.test(s) && !s.startsWith("-") && !s.endsWith("-"))
        && Object.values(routes).every(route => route?.publicHost === d.publicHost)
        && !form.fields.some(f => "lookup" in f)
        && !["target","page","search","within"].some(k => k in d)
        && (!("mapValues" in d) || (d.mapValues === true && /^\/[^/~]+$/.test(d.items)))
        && (!("bodyMiB" in d) || d.bodyMiB === 2 || (d.bodyMiB === 10 && d.mapValues && form.httpBodyMiB === 10)));
    } else require(!("mapValues" in d || "bodyMiB" in d));
    const params = new Set(), parents = new Set();
    function param(k) {
      require(string(k) && k.length <= 64 && /^[\w.-]+(?:\[[\w.-]+\]){0,8}$/.test(k)
        && ![...params].some(p => k === p || k.startsWith(p+"[") || p.startsWith(k+"[")));
      params.add(k);
      require(params.size <= 8);
    }
    function parent(k) {
      require(key(k) && form.fields.slice(0, i).some(f => f.name === k && ["select", "string"].includes(f.type)));
      parents.add(k);
      require(parents.size <= 4);
    }
    if ("target" in d) {
      const ids = connections(d);
      require(key(d.target) && ids.every(key) && new Set(ids).size === ids.length && ids.length <= 16
        && (ids.length > 1 || !Array.isArray(d.connection)) && object(d.when) && Object.keys(d.when).length);
      for (const [k, values] of Object.entries(d.when)) {
        parent(k);
        const f = form.fields.find(f => f.name === k);
        require(f.type === "select" && list(values, v => literal(v) && v.trim() && f.options.some(o => o.value === v)));
      }
      if ("scope" in d) {
        parent(d.scope);
        const count = d.path.split("/").filter(s => s === `{${d.scope}}`).length;
        require(form.fields.some(f => f.name === d.scope && f.type === "string")
          && count <= 1 && (count === 1 ? key(d.inherit) : !("inherit" in d)));
      } else require(!("inherit" in d));
    } else require(!["when","connection","scope","inherit"].some(k => k in d));
    for (const [t, old] of prior) if (t === target) {
      require(old.target && d.target && (!connections(d).some(id => connections(old).includes(id)) ||
        Object.entries(d.when).some(([k, vs]) => Array.isArray(old.when[k]) && vs.every(v => !old.when[k].includes(v)))));
    }
    prior.push([target,d]);
    for (const s of d.path.slice(1).split("/")) {
      if (s.startsWith("{") && s.endsWith("}")) parent(s.slice(1,-1));
      else require(s !== "." && /^[a-zA-Z0-9_.~-]+$/.test(s));
    }
    if ("query" in d) {
      require(object(d.query));
      for (const [k,v] of Object.entries(d.query)) {
        param(k);
        if (only(v, ["value"])) require(literal(v.value));
        else if (only(v, ["a1Header"])) parent(v.a1Header);
        else {
          require(only(v, ["field","optional"]) && (!("optional" in v) || typeof v.optional === "boolean"));
          parent(v.field);
        }
      }
    }
    if ("search" in d) param(d.search);
    if ("page" in d) {
      if (only(d.page, ["param","size"])) {
        param(d.page.param);
        if ("size" in d.page) param(d.page.size);
      } else {
        require(only(d.page, ["cursor","next"]) && pointer(d.page.next));
        param(d.page.cursor);
      }
    }
    if ("within" in d) {
      require(only(d.within, ["match","field","items"]) && pointer(d.within.match) && pointer(d.within.items));
      parent(d.within.field);
    }
  }
}

export function schema(descriptor) {
  check(Array.isArray(descriptor?.fields), "fields", "expected an array");
  const dependencies = new Map();
  for (const [i, field] of descriptor.fields.entries()) {
    const path = `fields[${i}]`;
    check(nonempty(field?.name) && !["credential", "$expressions"].includes(field.name)
      && !dependencies.has(field.name), `${path}.name`, "empty, reserved or duplicate key");
    check(nonempty(field.label), `${path}.label`, "expected text");
    for (const key of ["required", "runtimeExpression", "expression", "templateKeyValues", "searchable"]) {
      if (key in field) check(typeof field[key] === "boolean", `${path}.${key}`, "expected boolean");
    }
    for (const key of ["description", "placeholder"]) {
      if (key in field) check(string(field[key]), `${path}.${key}`, "expected text");
    }
    if ("lookup" in field || "lookupParent" in field) {
      const valid = ["repositories", "projects"].includes(field.lookup)
        ? !("lookupParent" in field)
        : ["branches", "labels", "labelIds"].includes(field.lookup)
          && dependencies.get(field.lookupParent)?.field.type === "string";
      check(field.type === "string" && valid, `${path}.lookup`, "invalid profile or parent");
    }
    const choices = new Set();
    const parent = dependencies.get(field.dependsOn)?.field;
    const literal = f => f?.type === "select" && f.runtimeExpression === false && !f.expression;
    if ("dependsOn" in field) check(literal(parent) && literal(field), `${path}.dependsOn`, "expected preceding literal select");
    if ("searchable" in field) check(field.type === "select", `${path}.searchable`, "expected select");
    if (field.type === "select") {
      check(Array.isArray(field.options) && field.options.length, `${path}.options`, "expected choices");
      for (const [j, choice] of field.options.entries()) {
        check(nonempty(choice?.label) && string(choice.value) && !choices.has(choice.value),
          `${path}.options[${j}]`, "invalid or duplicate choice");
        choices.add(choice.value);
        const selected = field.default === choice.value;
        const initial = (field.initial ?? field.default) === choice.value;
        if ("disabled" in choice) check(typeof choice.disabled === "boolean" && !(choice.disabled && (selected || initial)),
          `${path}.options[${j}]`, "invalid disabled choice");
        if ("aliases" in choice) check(Array.isArray(choice.aliases) && choice.aliases.length <= 8
          && choice.aliases.every(s => nonempty(s) && utf8Length(s) <= 64), `${path}.options[${j}]`, "invalid aliases");
        if (parent) check(list(choice.parents, key => parent.options.some(o => o.value === key))
          && (!selected || choice.parents.includes(parent.default))
          && (!initial || choice.parents.includes(parent.initial ?? parent.default)), `${path}.options[${j}].parents`, "incompatible parent");
        else check(!("parents" in choice), `${path}.options[${j}].parents`, "missing dependsOn");
      }
      if ("initial" in field) check(choices.has(field.initial), `${path}.initial`, "invalid choice");
    } else check(!("options" in field), `${path}.options`, "expected select");
    const validators = new Map([
      ["string", string], ["text", string], ["code", string], ["number", Number.isFinite],
      ["boolean", v => typeof v === "boolean"], ["select", v => choices.has(v)],
      ["keyValue", v => Array.isArray(v) && v.every(row => string(row?.name) && string(row?.value))],
    ]);
    check(validators.has(field.type), `${path}.type`, "unsupported control");
    if ("default" in field) check(validators.get(field.type)(field.default), `${path}.default`, "invalid value");
    const conditions = "showIf" in field ? field.showIf : undefined;
    if ("showIf" in field) {
      check(object(conditions) && Object.keys(conditions).length, `${path}.showIf`, "expected conditions");
      for (const [key, values] of Object.entries(conditions)) {
        check(list(values, string), `${path}.showIf.${key}`, "expected string values");
      }
    }
    const refs = Object.keys(conditions ?? {});
    if (parent) refs.push(parent.name);
    dependencies.set(field.name, { field, path, refs });
  }
  validateLookups(descriptor);
  for (const { path, refs } of dependencies.values()) {
    for (const key of refs) check(dependencies.has(key), `${path}.showIf.${key}`, "unknown field");
  }
  while (dependencies.size) {
    const before = dependencies.size;
    for (const [key, { refs }] of dependencies) {
      if (refs.every(ref => !dependencies.has(ref))) dependencies.delete(key);
    }
    if (before === dependencies.size) throw new Error(`${dependencies.values().next().value.path}.showIf: cyclic dependency`);
  }
  // Component guests can be built without the Web TextEncoder global.
  const bytes = utf8Length(JSON.stringify(descriptor));
  check(bytes <= 32768, "fields", "schema exceeds 32 KiB");
  return descriptor;
}

function bindings({ kinds, required = true }, types) {
  check(list(kinds, nonempty) && kinds.length <= 64 && new Set(kinds).size === kinds.length,
    "credential_bindings.kinds", "expected unique node kinds");
  check(typeof required === "boolean", "credential_bindings.required", "expected boolean");
  check(list(types, validName) && types.length <= 16 && new Set(types).size === types.length,
    "credential_bindings.type", "invalid or duplicate type");
  return types.map(type => ({ type, kinds, required }));
}

export function provider(spec) {
  const pin = string(spec.pin) && /^[a-zA-Z0-9_-]{1,64}@(\d+\.\d+\.\d+)#[0-9a-f]{64}$/.exec(spec.pin);
  check(pin && pin[1].length <= 64 && pin[1].split(".").every(n => !/^0\d/.test(n)
    && (n.length < 20 || n.length === 20 && n <= "18446744073709551615")),
    "requires_provider", "expected id@version#sha256");
  for (const key of Object.keys(spec)) {
    check(["pin", "types", "kinds", "required"].includes(key), `requires_provider.${key}`, "expected binding metadata only");
  }
  return { requires_provider: spec.pin, credential_bindings: bindings(spec, spec.types) };
}

// Help limits are in Unicode characters. Public values use UTF-8 bytes.
const helpLimits = new Map([["label", 80], ["description", 300], ["placeholder", 200]]);
const plain = value => string(value) && !/\p{Cc}/u.test(value);
const help = (key, value) => helpLimits.has(key) && plain(value) && nonempty(value)
  && [...value].length <= helpLimits.get(key);
const publicValue = (value, max) => plain(value) && utf8Length(value) <= max;

function checkChoices(path, field) {
  const choices = new Set();
  for (const [j, choice] of (field.options ?? []).entries()) {
    check(help("label", choice?.label) && nonempty(choice.value) && publicValue(choice.value, 100) && Object.keys(choice).length === 2
      && !choices.has(choice.value), `${path}.options[${j}]`, "invalid or duplicate choice");
    choices.add(choice.value);
  }
  if (choices.size && "default" in field) check(choices.has(field.default), `${path}.default`, "unknown choice");
}

// Offer HMAC-SHA256 only, unless the publisher lists the permitted methods.
function signatureMethod(meta) {
  const path = "credential_types.fields.signature_method";
  check(object(meta) && Object.entries(meta).every(([k, v]) => k === "name" && nonempty(v)
    || k === "default" && string(v) || k === "options" && Array.isArray(v) && v.length > 0 || help(k, v)),
    path, "expected field metadata");
  const field = { name: "signature_method", label: "Signature method", secret: false, default: "HMAC-SHA256",
    options: [option("HMAC-SHA256", "HMAC-SHA256")], ...meta };
  for (const [j, choice] of field.options.entries()) {
    check(["HMAC-SHA256", "HMAC-SHA1"].includes(choice?.value), `${path}.options[${j}]`, "expected HMAC-SHA256 or HMAC-SHA1");
  }
  checkChoices(path, field);
  return field;
}

export function connection(spec) {
  const { id, label, kind, expose = false, public_fields = [] } = spec;
  const credential_bindings = bindings(spec, [id]);
  for (const key of Object.keys(spec)) {
    check(["id", "label", "kind", "kinds", "origin", "service_url", "header", "token_url",
      "token_path", "scope", "test_path", "fields", "public_fields", "expose", "required"].includes(key),
    `credential_types.${key}`, "expected preset metadata only");
  }
  check(typeof expose === "boolean", "credential_types.expose", "expected boolean");
  check(help("label", label), "credential_types.label", "expected a short plain-text label");
  check(string(spec.origin) && !("service_url" in spec) || object(spec.service_url) && !("origin" in spec),
    "credential_types", "declare either origin or service_url");
  if ("origin" in spec) check(/^https:\/\/[^/\\?#@*\s]+$/.test(spec.origin),
    "credential_types.origin", "expected a fixed HTTPS origin");
  if ("test_path" in spec) {
    const path = spec.test_path;
    check(plain(path) && path.startsWith("/") && !path.startsWith("//") && !/[\\?#%]/.test(path)
      && !path.split("/").some(part => part === "." || part === ".."),
      "credential_types.test_path", "expected a service-relative path");
  }
  for (const [key, value] of Object.entries(spec.service_url ?? {})) {
    check(key === "path" ? typeof value === "boolean" : help(key, value),
      `credential_types.service_url.${key}`, "expected URL metadata");
  }
  const oauth = kind === "oauth2_client_credentials";
  if ("header" in spec) check(kind === "header" && string(spec.header) && /^[a-zA-Z0-9-]{1,80}$/.test(spec.header),
    "credential_types.header", "expected an API key header name");
  if ("scope" in spec) check(oauth && publicValue(spec.scope, 1024), "credential_types.scope", "invalid OAuth scope");
  if ("token_url" in spec) check(oauth && string(spec.token_url)
    && /^https:\/\/[^/@:?#\\\s]+(?:[/?][^#\\\s]*)?$/.test(spec.token_url),
    "credential_types.token_url", "expected a public HTTPS token endpoint");
  // The host appends this path to each account's Service URL.
  if ("token_path" in spec) check(oauth && !("token_url" in spec) && "service_url" in spec
    && string(spec.token_path) && spec.token_path.length <= 256
    && /^(?:\/(?!\.{1,2}(?:\/|$))[A-Za-z0-9._~-]+)+$/.test(spec.token_path),
    "credential_types.token_path", "expected a plain path below service_url, without token_url");
  const auth = { kind };
  let roles;
  if (kind === "bearer") roles = [["token", "Access token", true]];
  else if (kind === "header" && nonempty(spec.header)) {
    auth.name = spec.header;
    roles = [["value", "API key", true]];
  } else if (kind === "basic") roles = [["username", "Username", false], ["password", "Password", true]];
  else if (kind === "oauth1") roles = [["consumer_key", "Consumer key", false], ["consumer_secret", "Consumer secret", true],
    ["token", "Access token", true], ["token_secret", "Access token secret", true]];
  else if (oauth && (nonempty(spec.token_url) || nonempty(spec.token_path))) {
    for (const key of ["token_url", "token_path"]) if (key in spec) auth[key] = spec[key];
    if ("scope" in spec) auth.scope = spec.scope;
    roles = [["client_id", "Client ID", false], ["client_secret", "Client secret", true]];
  } else throw new Error("credential_types.auth: unsupported or incomplete preset");
  if ("fields" in spec) {
    check(object(spec.fields), "credential_types.fields", "expected field metadata");
    for (const key of Object.keys(spec.fields)) {
      check(roles.some(([role]) => role === key) || kind === "oauth1" && key === "signature_method",
        `credential_types.fields.${key}`, "unknown role");
    }
  }
  const names = new Set();
  const fields = roles.map(([role, label, secret]) => {
    const meta = spec.fields && role in spec.fields ? spec.fields[role] : {};
    const path = `credential_types.fields.${role}`;
    check(object(meta) && Object.entries(meta).every(([k, v]) => k === "name" && nonempty(v) || help(k, v)),
      path, "expected field metadata");
    const name = meta.name ?? (role === "value" ? "api_key" : role);
    check(fieldName(name) && !names.has(name), `${path}.name`, "invalid or duplicate name");
    names.add(name);
    auth[role] = name;
    return { name, label, secret, ...meta };
  });
  // The signature method counts toward the host's limit of eight connection fields.
  const limit = kind === "oauth1" ? 7 : 8;
  if (kind === "oauth1") {
    const field = signatureMethod(spec.fields && "signature_method" in spec.fields ? spec.fields.signature_method : {});
    check(fieldName(field.name) && !names.has(field.name),
      "credential_types.fields.signature_method.name", "invalid or duplicate name");
    names.add(field.name);
    auth.signature_method = field.name;
    fields.push(field);
  }
  check(Array.isArray(public_fields) && public_fields.length <= limit, "credential_types.public_fields", `expected at most ${limit} fields`);
  for (const [i, field] of public_fields.entries()) {
    const path = `credential_types.public_fields[${i}]`;
    check(fieldName(field?.name) && !names.has(field.name) && nonempty(field.label), path, "expected unique public field metadata");
    for (const [key, value] of Object.entries(field)) {
      check(key === "name" || help(key, value)
        || key === "required" && typeof value === "boolean" || key === "default" && publicValue(value, 1024)
        || key === "options" && Array.isArray(value) && value.length <= 32, `${path}.${key}`, "expected public field metadata");
    }
    checkChoices(path, field);
    names.add(field.name);
    fields.push({ ...field, secret: false });
  }
  const definition = { id, label, auth, fields, expose };
  for (const key of ["origin", "service_url", "test_path"]) if (key in spec) definition[key] = spec[key];
  return { credential_types: [definition], credential_bindings };
}
