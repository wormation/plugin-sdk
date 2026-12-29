"""Build node descriptors and manifest fragments without importing guest bindings."""
import json
import math
import re


def _input(kind):
    def field(name, label, **settings):
        return {**settings, "name": name, "label": label, "type": kind}
    return field


text = _input("string")
multiline = _input("text")
code = _input("code")
number = _input("number")
toggle = _input("boolean")
pairs = _input("keyValue")


def option(value, label):
    return {"value": value, "label": label}


def dependent_option(value, label, parents, aliases=()):
    return {**option(value, label), "parents": list(parents), **({"aliases": list(aliases)} if aliases else {})}


def searchable(field):
    return {**field, "searchable": True}


def depends_on(field, parent):
    return {**field, "dependsOn": parent, "runtimeExpression": False}


def lookup(field, profile, parent=None):
    return {**field, "lookup": profile, **({} if parent is None else {"lookupParent": parent})}


def select(name, label, options, **settings):
    return {**settings, "name": name, "label": label, "type": "select", "options": options}


def operation(options, label="Operation", **settings):
    settings.setdefault("runtimeExpression", False)
    return select("operation", label, options, **settings)


def resource(options, label="Resource", **settings):
    settings.setdefault("runtimeExpression", False)
    return select("resource", label, options, **settings)


def identifier(name, label, **settings):
    settings.setdefault("required", True)
    return text(name, label, **settings)


def payload(name, label="JSON payload", **settings):
    return code(name, label, **settings)


def query_parameters(name, label="Query parameters", **settings):
    return pairs(name, label, **settings)


def templates(field):
    result = {**field, "expression": True}
    if field["type"] == "keyValue":
        result["templateKeyValues"] = True
    return result


def when(field, key, values):
    return {**field, "showIf": {**field.get("showIf", {}), key: values}}


def paging(fields, operations):
    return [when(f, "operation", operations) for f in fields]


def _string(value):
    return isinstance(value, str)


def _nonempty(value):
    return _string(value) and bool(value.strip())


def _list(values, valid):
    return isinstance(values, list) and values and all(valid(v) for v in values)


def _name(value):
    return _string(value) and re.fullmatch(r"[a-z][a-z0-9_]{0,31}", value)


def _field_name(value):
    return _name(value) and value not in {
        "constructor", "prototype", "fingerprint", "origin", "header", "tls", "scope", "model",
        "host", "port", "database", "bucket", "accesstoken", "expiresat", "service_path",
    }


def _check(ok, path, reason):
    if not ok:
        raise ValueError(f"{path}: {reason}")


def with_lookup(form, field, declaration):
    """Return a checked copy with one service lookup added."""
    routes = form.get("lookups", {})
    _check(isinstance(routes, dict) and field not in routes, "lookups", "invalid or duplicate declaration")
    return schema({**form, "lookups": {**routes, field: declaration}})


def _validate_lookups(form):
    routes = form.get("lookups", {})
    fields = form["fields"]
    _check(isinstance(routes, dict) and not ("lookups" in form and "protectedHttp" in form)
           and len(routes) + sum("lookup" in f for f in fields) <= 16, "lookups", "invalid form or too many lookups")

    def only(o, *keys):
        return isinstance(o, dict) and set(o).issubset(keys)

    def key(s):
        return _string(s) and re.fullmatch(r"[a-zA-Z0-9_]{1,64}", s) and s not in {
            "credential", "constructor", "prototype", "__proto__"}

    def literal(s):
        return _string(s) and "{{" not in s and not re.search(
            r"[\x00-\x1f\x7f-\x9f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]", s)

    def pointer(s):
        return literal(s) and len(s.encode()) <= 256 and (not s or s.startswith("/")) and not re.search(r"~(?![01])", s)

    def connections(d):
        """One type, or 2 to 16 distinct types that share the route."""
        ids = d.get("connection")
        return ids if isinstance(ids, list) else [ids]

    prior = []
    for name, d in routes.items():
        def require(ok):
            _check(ok, f"lookups.{name}", "invalid declaration, target or parent")

        require(isinstance(d, dict))
        target = d.get("target", name)
        i = next((i for i, f in enumerate(fields) if f["name"] == target), None)
        require(key(name) and i is not None and "lookup" not in fields[i])
        field = fields[i]
        require(field["type"] == "string" or (field["type"] == "keyValue" and field.get("widget") == "columnMapping"
                and field.get("expression") is True and field.get("templateKeyValues") is True))
        require(only(d, "path", "query", "search", "page", "items", "within", "label", "value", "detail",
                     "target", "connection", "when", "scope", "inherit", "publicHost", "mapValues", "bodyMiB")
                and pointer(d.get("items")) and pointer(d.get("value")) and pointer(d.get("detail", ""))
                and _list(d.get("label"), pointer) and len(d["label"]) <= 2 and _string(d.get("path"))
                and d["path"].startswith("/") and len(d["path"].encode()) <= 256 and ".." not in d["path"])
        if "publicHost" in d:
            host = d["publicHost"]
            require(literal(host) and len(host) <= 253 and re.search(r"\.[a-z]{2,63}$", host)
                    and all(re.fullmatch("[a-z0-9-]{1,63}", s) and not s.startswith("-") and not s.endswith("-")
                            for s in host.split("."))
                    and all(isinstance(r, dict) and r.get("publicHost") == host for r in routes.values())
                    and not any("lookup" in f for f in fields)
                    and not set(d).intersection(("target", "page", "search", "within"))
                    and ("mapValues" not in d or (d["mapValues"] is True and re.fullmatch(r"/[^/~]+", d["items"])))
                    and (d.get("bodyMiB", 2) == 2 or (d["bodyMiB"] == 10 and d.get("mapValues") and form.get("httpBodyMiB") == 10)))
        else:
            require("mapValues" not in d and "bodyMiB" not in d)
        params, parents = set(), set()

        def param(k):
            require(_string(k) and len(k) <= 64 and re.fullmatch(r"[\w.-]+(?:\[[\w.-]+\]){0,8}", k, re.ASCII)
                    and not any(k == p or k.startswith(p+"[") or p.startswith(k+"[") for p in params))
            params.add(k)
            require(len(params) <= 8)

        def parent(k):
            require(key(k) and any(f["name"] == k and f["type"] in ("select", "string") for f in fields[:i]))
            parents.add(k)
            require(len(parents) <= 4)

        if "target" in d:
            ids = connections(d)
            require(key(target) and all(map(key, ids)) and len(set(ids)) == len(ids) <= 16
                    and (len(ids) > 1 or not isinstance(d.get("connection"), list))
                    and isinstance(d.get("when"), dict) and d["when"])
            for k, values in d["when"].items():
                parent(k)
                f = next(f for f in fields if f["name"] == k)
                require(f["type"] == "select" and _list(values, lambda v: literal(v) and v.strip()
                        and any(o["value"] == v for o in f["options"])))
            if "scope" in d:
                parent(d["scope"])
                count = d["path"].split("/").count("{" + d["scope"] + "}")
                require(any(f["name"] == d["scope"] and f["type"] == "string" for f in fields)
                        and count <= 1 and (key(d.get("inherit")) if count else "inherit" not in d))
            else:
                require("inherit" not in d)
        else:
            require(not {"scope", "inherit", "when", "connection"}.intersection(d))
        for t, old in prior:
            if t == target:
                require("target" in old and "target" in d and (set(connections(old)).isdisjoint(connections(d))
                        or any(k in old["when"] and set(vs).isdisjoint(old["when"][k]) for k, vs in d["when"].items())))
        prior.append((target, d))
        for segment in d["path"][1:].split("/"):
            if segment.startswith("{") and segment.endswith("}"):
                parent(segment[1:-1])
            else:
                require(segment != "." and re.fullmatch(r"[a-zA-Z0-9_.~-]+", segment))
        require(isinstance(d.get("query", {}), dict))
        for k, v in d.get("query", {}).items():
            param(k)
            if only(v, "value"):
                require(literal(v.get("value")))
            elif only(v, "a1Header"):
                parent(v.get("a1Header"))
            else:
                require(only(v, "field", "optional") and isinstance(v.get("optional", False), bool))
                parent(v.get("field"))
        if "search" in d:
            param(d["search"])
        if "page" in d:
            p = d["page"]
            if only(p, "param", "size"):
                param(p.get("param"))
                if "size" in p:
                    param(p["size"])
            else:
                require(only(p, "cursor", "next") and pointer(p.get("next")))
                param(p.get("cursor"))
        if "within" in d:
            w = d["within"]
            require(only(w, "match", "field", "items") and pointer(w.get("match")) and pointer(w.get("items")))
            parent(w.get("field"))


def schema(descriptor):
    """Validate before serializing with ensure_ascii=False and separators=(',', ':')."""
    _check(isinstance(descriptor, dict) and isinstance(descriptor.get("fields"), list),
           "fields", "expected an array")
    dependencies = {}
    for i, field in enumerate(descriptor["fields"]):
        path = f"fields[{i}]"
        _check(isinstance(field, dict) and _nonempty(field.get("name"))
               and field["name"] not in ("credential", "$expressions") and field["name"] not in dependencies,
               path + ".name", "empty, reserved or duplicate key")
        _check(_nonempty(field.get("label")), path + ".label", "expected text")
        for key in ("required", "runtimeExpression", "expression", "templateKeyValues", "searchable"):
            _check(key not in field or isinstance(field[key], bool), f"{path}.{key}", "expected boolean")
        for key in ("description", "placeholder"):
            _check(key not in field or _string(field[key]), f"{path}.{key}", "expected text")
        kind = field.get("type")
        if "lookup" in field or "lookupParent" in field:
            profile = field.get("lookup")
            valid = (profile in ("repositories", "projects") and "lookupParent" not in field
                     or profile in ("branches", "labels", "labelIds")
                     and any(p["type"] == "string" and p["name"] == field.get("lookupParent")
                             for p in descriptor["fields"][:i]))
            _check(kind == "string" and valid, path + ".lookup", "invalid profile or parent")
        choices = set()
        parent = None
        if "dependsOn" in field:
            parent = next((p for p in descriptor["fields"][:i] if p["name"] == field["dependsOn"]), None)
            _check(parent and all(f["type"] == "select" and f.get("runtimeExpression") is False
                                  and not f.get("expression") for f in (parent, field)),
                   path + ".dependsOn", "expected preceding literal select")
        _check("searchable" not in field or kind == "select", path + ".searchable", "expected select")
        if kind == "select":
            _check(isinstance(field.get("options"), list) and field["options"], path + ".options", "expected choices")
            for j, choice in enumerate(field["options"]):
                _check(isinstance(choice, dict) and _nonempty(choice.get("label")) and _string(choice.get("value"))
                       and choice["value"] not in choices, f"{path}.options[{j}]", "invalid or duplicate choice")
                choices.add(choice["value"])
                selected = field.get("default") == choice["value"]
                initial = field.get("initial", field.get("default")) == choice["value"]
                _check(isinstance(choice.get("disabled", False), bool) and not ((selected or initial) and choice.get("disabled")),
                       f"{path}.options[{j}]", "invalid disabled choice")
                aliases = choice.get("aliases", [])
                _check(isinstance(aliases, list) and len(aliases) <= 8
                       and all(_nonempty(s) and len(s.encode()) <= 64 for s in aliases),
                       f"{path}.options[{j}]", "invalid aliases")
                if parent:
                    keys = choice.get("parents")
                    _check(_list(keys, lambda key: any(o["value"] == key for o in parent["options"]))
                           and (not selected or parent.get("default") in keys)
                           and (not initial or parent.get("initial", parent.get("default")) in keys),
                           f"{path}.options[{j}].parents", "incompatible parent")
                else:
                    _check("parents" not in choice, f"{path}.options[{j}].parents", "missing dependsOn")
            if "initial" in field:
                _check(_string(field["initial"]) and field["initial"] in choices, path + ".initial", "invalid choice")
        else:
            _check("options" not in field, path + ".options", "expected select")
        validators = {
            "string": _string, "text": _string, "code": _string,
            "number": lambda v: type(v) in (float, int) and math.isfinite(v),
            "boolean": lambda v: isinstance(v, bool),
            "select": lambda v: _string(v) and v in choices,
            "keyValue": lambda v: isinstance(v, list) and all(isinstance(row, dict)
                        and _string(row.get("name")) and _string(row.get("value")) for row in v),
        }
        _check(_string(kind) and kind in validators, path + ".type", "unsupported control")
        if "default" in field:
            _check(validators[kind](field["default"]), path + ".default", "invalid value")
        conditions = field.get("showIf", {})
        if "showIf" in field:
            _check(isinstance(conditions, dict) and conditions, path + ".showIf", "expected conditions")
            for key, values in conditions.items():
                _check(_list(values, _string), f"{path}.showIf.{key}", "expected string values")
        dependencies[field["name"]] = (path, set(conditions) | ({parent["name"]} if parent else set()))
    _validate_lookups(descriptor)
    for path, refs in dependencies.values():
        for key in refs:
            _check(key in dependencies, f"{path}.showIf.{key}", "unknown field")
    while dependencies:
        before = len(dependencies)
        for name, (_, refs) in list(dependencies.items()):
            if refs.isdisjoint(dependencies):
                del dependencies[name]
        if before == len(dependencies):
            path, _ = next(iter(dependencies.values()))
            raise ValueError(f"{path}.showIf: cyclic dependency")
    encoded = json.dumps(descriptor, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    _check(len(encoded.encode()) <= 32768, "fields", "schema exceeds 32 KiB")
    return descriptor


def _bindings(spec, types):
    kinds = spec.get("kinds")
    required = spec.get("required", True)
    _check(_list(kinds, _nonempty) and len(kinds) <= 64 and len(set(kinds)) == len(kinds),
           "credential_bindings.kinds", "expected unique node kinds")
    _check(isinstance(required, bool), "credential_bindings.required", "expected boolean")
    _check(_list(types, _name) and len(types) <= 16 and len(set(types)) == len(types),
           "credential_bindings.type", "invalid or duplicate type")
    return [{"type": key, "kinds": kinds, "required": required} for key in types]


def provider(spec):
    pin = spec.get("pin")
    match = _string(pin) and re.fullmatch(r"[A-Za-z0-9_-]{1,64}@([0-9]+\.[0-9]+\.[0-9]+)#[0-9a-f]{64}", pin)
    _check(match and len(match[1]) <= 64 and
           all(str(int(n)) == n and int(n) < 2**64 for n in match[1].split(".")),
           "requires_provider", "expected id@version#sha256")
    for key in spec:
        _check(key in ("pin", "types", "kinds", "required"),
               f"requires_provider.{key}", "expected binding metadata only")
    return {"requires_provider": pin, "credential_bindings": _bindings(spec, spec.get("types"))}


def _plain(value):
    return _string(value) and not re.search(r"[\x00-\x1f\x7f-\x9f]", value)


def _help(key, value):
    limits = {"label": 80, "description": 300, "placeholder": 200}
    return key in limits and _plain(value) and _nonempty(value) and len(value) <= limits[key]


def _public_value(value, maximum):
    return _plain(value) and len(value.encode()) <= maximum


def _check_choices(path, field):
    choices = set()
    for j, choice in enumerate(field.get("options", [])):
        _check(isinstance(choice, dict) and len(choice) == 2 and _help("label", choice.get("label"))
               and _nonempty(choice.get("value")) and _public_value(choice["value"], 100) and choice["value"] not in choices,
               f"{path}.options[{j}]", "invalid or duplicate choice")
        choices.add(choice["value"])
    if choices and "default" in field:
        _check(field["default"] in choices, f"{path}.default", "unknown choice")


def _signature_method(meta):
    """Offer HMAC-SHA256 only, unless the publisher lists the permitted methods."""
    path = "credential_types.fields.signature_method"
    _check(isinstance(meta, dict) and all(
        k == "name" and _nonempty(v) or k == "default" and _string(v)
        or k == "options" and isinstance(v, list) and v or _help(k, v) for k, v in meta.items()),
        path, "expected field metadata")
    field = {"name": "signature_method", "label": "Signature method", "secret": False, "default": "HMAC-SHA256",
             "options": [option("HMAC-SHA256", "HMAC-SHA256")], **meta}
    for j, choice in enumerate(field["options"]):
        _check(isinstance(choice, dict) and choice.get("value") in ("HMAC-SHA256", "HMAC-SHA1"),
               f"{path}.options[{j}]", "expected HMAC-SHA256 or HMAC-SHA1")
    _check_choices(path, field)
    return field


def connection(spec):
    bindings = _bindings(spec, [spec.get("id")])
    for key in spec:
        _check(key in ("id", "label", "kind", "kinds", "origin", "service_url", "header", "token_url",
                       "token_path", "scope", "test_path", "fields", "public_fields", "expose", "required"),
               f"credential_types.{key}", "expected preset metadata only")
    expose = spec.get("expose", False)
    _check(isinstance(expose, bool), "credential_types.expose", "expected boolean")
    _check(_help("label", spec.get("label")), "credential_types.label", "expected a short plain-text label")
    _check(_string(spec.get("origin")) and "service_url" not in spec or
           isinstance(spec.get("service_url"), dict) and "origin" not in spec,
           "credential_types", "declare either origin or service_url")
    if "origin" in spec:
        _check(re.fullmatch(r"https://[^/\\?#@*\s]+", spec["origin"]),
               "credential_types.origin", "expected a fixed HTTPS origin")
    if "test_path" in spec:
        path = spec["test_path"]
        _check(_plain(path) and path.startswith("/") and not path.startswith("//") and not re.search(r"[\\?#%]", path)
               and not any(part in (".", "..") for part in path.split("/")),
               "credential_types.test_path", "expected a service-relative path")
    for key, value in spec.get("service_url", {}).items():
        _check(isinstance(value, bool) if key == "path" else _help(key, value),
               f"credential_types.service_url.{key}", "expected URL metadata")
    kind = spec.get("kind")
    oauth = kind == "oauth2_client_credentials"
    if "header" in spec:
        _check(kind == "header" and _string(spec["header"]) and re.fullmatch(r"[a-zA-Z0-9-]{1,80}", spec["header"]),
               "credential_types.header", "expected an API key header name")
    if "scope" in spec:
        _check(oauth and _public_value(spec["scope"], 1024), "credential_types.scope", "invalid OAuth scope")
    if "token_url" in spec:
        _check(oauth and _string(spec["token_url"]) and re.fullmatch(r"https://[^/@:?#\\\s]+(?:[/?][^#\\\s]*)?", spec["token_url"]),
               "credential_types.token_url", "expected a public HTTPS token endpoint")
    if "token_path" in spec:
        # The host appends this path to each account's Service URL.
        _check(oauth and "token_url" not in spec and "service_url" in spec
               and _string(spec["token_path"]) and len(spec["token_path"]) <= 256
               and re.fullmatch(r"(?:/(?!\.{1,2}(?:/|\Z))[A-Za-z0-9._~-]+)+", spec["token_path"]),
               "credential_types.token_path", "expected a plain path below service_url, without token_url")
    auth = {"kind": kind}
    if kind == "bearer":
        roles = [("token", "Access token", True)]
    elif kind == "header" and _nonempty(spec.get("header")):
        auth["name"] = spec["header"]
        roles = [("value", "API key", True)]
    elif kind == "basic":
        roles = [("username", "Username", False), ("password", "Password", True)]
    elif kind == "oauth1":
        roles = [("consumer_key", "Consumer key", False), ("consumer_secret", "Consumer secret", True),
                 ("token", "Access token", True), ("token_secret", "Access token secret", True)]
    elif oauth and (_nonempty(spec.get("token_url")) or _nonempty(spec.get("token_path"))):
        auth.update({key: spec[key] for key in ("token_url", "token_path") if key in spec})
        if "scope" in spec:
            auth["scope"] = spec["scope"]
        roles = [("client_id", "Client ID", False), ("client_secret", "Client secret", True)]
    else:
        raise ValueError("credential_types.auth: unsupported or incomplete preset")
    metadata = spec.get("fields", {})
    _check(isinstance(metadata, dict), "credential_types.fields", "expected field metadata")
    for key in metadata:
        _check(any(role == key for role, _, _ in roles) or kind == "oauth1" and key == "signature_method",
               f"credential_types.fields.{key}", "unknown role")
    names = set()
    fields = []
    for role, label, secret in roles:
        meta = metadata.get(role, {})
        path = f"credential_types.fields.{role}"
        _check(isinstance(meta, dict) and all(k == "name" and _nonempty(v) or _help(k, v)
               for k, v in meta.items()), path, "expected field metadata")
        name = meta.get("name", "api_key" if role == "value" else role)
        _check(_field_name(name) and name not in names, path + ".name", "invalid or duplicate name")
        names.add(name)
        auth[role] = name
        fields.append({"name": name, "label": label, "secret": secret, **meta})
    # The signature method counts toward the host's limit of eight connection fields.
    limit = 7 if kind == "oauth1" else 8
    if kind == "oauth1":
        field = _signature_method(metadata.get("signature_method", {}))
        _check(_field_name(field["name"]) and field["name"] not in names,
               "credential_types.fields.signature_method.name", "invalid or duplicate name")
        names.add(field["name"])
        auth["signature_method"] = field["name"]
        fields.append(field)
    extra = spec.get("public_fields", [])
    _check(isinstance(extra, list) and len(extra) <= limit,
           "credential_types.public_fields", f"expected at most {limit} fields")
    for index, field in enumerate(extra):
        path = f"credential_types.public_fields[{index}]"
        _check(isinstance(field, dict) and _field_name(field.get("name")) and field["name"] not in names
               and _nonempty(field.get("label")), path, "expected unique public field metadata")
        for key, value in field.items():
            _check(key == "name" or _help(key, value)
                   or key == "required" and isinstance(value, bool) or key == "default" and _public_value(value, 1024)
                   or key == "options" and isinstance(value, list) and len(value) <= 32,
                   f"{path}.{key}", "expected public field metadata")
        _check_choices(path, field)
        names.add(field["name"])
        fields.append({**field, "secret": False})
    definition = {"id": spec["id"], "label": spec["label"], "auth": auth, "fields": fields, "expose": expose}
    for key in ("origin", "service_url", "test_path"):
        if key in spec:
            definition[key] = spec[key]
    return {"credential_types": [definition], "credential_bindings": bindings}
