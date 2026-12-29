use super::text;
use serde_json::{Value, json};
use std::collections::BTreeSet;

fn identifier(s: &str) -> bool {
    s.len() <= 32
        && s.as_bytes().first().is_some_and(u8::is_ascii_lowercase)
        && s.bytes()
            .all(|c| c.is_ascii_lowercase() || c.is_ascii_digit() || c == b'_')
}

// Help limits are in Unicode characters. Public values use UTF-8 bytes.
fn help(key: &str, value: &Value) -> bool {
    let max = match key {
        "label" => 80,
        "description" => 300,
        "placeholder" => 200,
        _ => return false,
    };
    text(value)
        && value
            .as_str()
            .is_some_and(|s| s.chars().count() <= max && !s.contains(char::is_control))
}

fn public_value(value: &Value, max: usize) -> bool {
    value
        .as_str()
        .is_some_and(|s| s.len() <= max && !s.contains(char::is_control))
}

// These public metadata keys belong to the host (credentials/src/plugin.rs).
fn field_name(name: &str) -> bool {
    identifier(name)
        && !matches!(
            name,
            "constructor"
                | "prototype"
                | "fingerprint"
                | "origin"
                | "header"
                | "tls"
                | "scope"
                | "model"
                | "host"
                | "port"
                | "database"
                | "bucket"
                | "accesstoken"
                | "expiresat"
                | "service_path"
        )
}

// The host rejects any other OAuth 1.0a signature method.
const SIGNATURE_METHODS: [&str; 2] = ["HMAC-SHA256", "HMAC-SHA1"];

fn check_choices(path: &str, field: &Value) -> Result<(), String> {
    let Some(options) = field["options"].as_array() else {
        return Ok(());
    };
    let mut choices = BTreeSet::new();
    for (j, choice) in options.iter().enumerate() {
        if !help("label", &choice["label"])
            || !text(&choice["value"])
            || !public_value(&choice["value"], 100)
            || choice.as_object().unwrap().len() != 2
            || !choices.insert(choice["value"].as_str().unwrap())
        {
            return Err(format!("{path}.options[{j}]: invalid or duplicate choice"));
        }
    }
    if !options.is_empty()
        && field["default"]
            .as_str()
            .is_some_and(|v| !choices.contains(v))
    {
        return Err(format!("{path}.default: unknown choice"));
    }
    Ok(())
}

/// Offer HMAC-SHA256 only, unless the publisher lists the permitted methods.
fn signature_method(metadata: Option<&Value>) -> Result<Value, String> {
    let path = "credential_types.fields.signature_method";
    let mut field = json!({"name":"signature_method","label":"Signature method","secret":false,
        "default":"HMAC-SHA256","options":[{"value":"HMAC-SHA256","label":"HMAC-SHA256"}]});
    if let Some(metadata) = metadata {
        let map = metadata
            .as_object()
            .filter(|m| {
                m.iter().all(|(k, v)| match k.as_str() {
                    "name" => text(v),
                    "default" => v.is_string(),
                    "options" => v.as_array().is_some_and(|v| !v.is_empty()),
                    _ => help(k, v),
                })
            })
            .ok_or_else(|| format!("{path}: expected field metadata"))?;
        field.as_object_mut().unwrap().extend(map.clone());
    }
    for (j, choice) in field["options"].as_array().unwrap().iter().enumerate() {
        if !choice["value"]
            .as_str()
            .is_some_and(|v| SIGNATURE_METHODS.contains(&v))
        {
            return Err(format!(
                "{path}.options[{j}]: expected HMAC-SHA256 or HMAC-SHA1"
            ));
        }
    }
    check_choices(path, &field)?;
    Ok(field)
}

fn bindings(spec: &Value, types: &[&str]) -> Result<Value, String> {
    let kinds = spec["kinds"]
        .as_array()
        .filter(|v| (1..=64).contains(&v.len()) && v.iter().all(text))
        .ok_or("credential_bindings.kinds: expected node kinds")?;
    let mut seen = BTreeSet::new();
    if kinds.iter().any(|v| !seen.insert(v.as_str().unwrap())) {
        return Err("credential_bindings.kinds: duplicate node kind".into());
    }
    let required = spec
        .get("required")
        .unwrap_or(&Value::Bool(true))
        .as_bool()
        .ok_or("credential_bindings.required: expected boolean")?;
    let mut ids = BTreeSet::new();
    if !(1..=16).contains(&types.len()) || types.iter().any(|id| !identifier(id) || !ids.insert(id))
    {
        return Err("credential_bindings.type: invalid or duplicate type".into());
    }
    Ok(Value::Array(
        types
            .iter()
            .map(|id| json!({"type":id,"kinds":kinds,"required":required}))
            .collect(),
    ))
}

/// Bind to an exact provider contract. Never copy the provider's destination policy.
pub fn provider(spec: &Value) -> Result<Value, String> {
    let pin = spec["pin"].as_str().unwrap_or_default();
    let valid = pin.split_once('#').is_some_and(|(address, digest)| {
        digest.len() == 64
            && digest
                .bytes()
                .all(|b| b.is_ascii_hexdigit() && !b.is_ascii_uppercase())
            && address.split_once('@').is_some_and(|(id, version)| {
                (1..=64).contains(&id.len())
                    && id
                        .bytes()
                        .all(|c| c.is_ascii_alphanumeric() || matches!(c, b'-' | b'_'))
                    && version.len() <= 64
                    && version.split('.').count() == 3
                    && version
                        .split('.')
                        .all(|v| v.parse::<u64>().is_ok_and(|n| n.to_string() == v))
            })
    });
    if !valid {
        return Err("requires_provider: expected id@version#sha256".into());
    }
    for key in spec.as_object().unwrap().keys() {
        if !matches!(key.as_str(), "pin" | "types" | "kinds" | "required") {
            return Err(format!(
                "requires_provider.{key}: expected binding metadata only"
            ));
        }
    }
    let types: Vec<_> = spec["types"]
        .as_array()
        .into_iter()
        .flatten()
        .map(|v| v.as_str().unwrap_or_default())
        .collect();
    Ok(json!({"requires_provider":pin,"credential_bindings":bindings(spec,&types)?}))
}

fn check_destination(spec: &Value) -> Result<(), String> {
    if !matches!(
        (spec.get("origin"), spec.get("service_url")),
        (Some(Value::String(_)), None) | (None, Some(Value::Object(_)))
    ) {
        return Err("credential_types: declare either origin or service_url".into());
    }
    // Catch misplaced values early. The packer checks parsed URLs, grants and host policy.
    if let Some(origin) = spec["origin"].as_str()
        && !origin.strip_prefix("https://").is_some_and(|host| {
            !host.is_empty()
                && !host.contains(['/', '\\', '?', '#', '@', '*'])
                && !host.contains(char::is_whitespace)
        })
    {
        return Err("credential_types.origin: expected a fixed HTTPS origin".into());
    }
    if let Some(path) = spec.get("test_path")
        && !path.as_str().is_some_and(|s| {
            s.starts_with('/')
                && !s.starts_with("//")
                && !s.contains(['\\', '?', '#', '%'])
                && !s.contains(char::is_control)
                && !s.split('/').any(|part| matches!(part, "." | ".."))
        })
    {
        return Err("credential_types.test_path: expected a service-relative path".into());
    }
    if let Some(url) = spec["service_url"].as_object() {
        for (key, value) in url {
            if !match key.as_str() {
                "path" => value.is_boolean(),
                _ => help(key, value),
            } {
                return Err(format!(
                    "credential_types.service_url.{key}: expected URL metadata"
                ));
            }
        }
    }
    Ok(())
}

fn check_auth(spec: &Value, kind: &str) -> Result<(), String> {
    if let Some(value) = spec.get("header")
        && (kind != "header"
            || !value.as_str().is_some_and(|s| {
                (1..=80).contains(&s.len())
                    && s.bytes().all(|c| c.is_ascii_alphanumeric() || c == b'-')
            }))
    {
        return Err("credential_types.header: expected an API key header name".into());
    }
    let oauth = kind == "oauth2_client_credentials";
    if let Some(scope) = spec.get("scope")
        && !(oauth && public_value(scope, 1024))
    {
        return Err("credential_types.scope: invalid OAuth scope".into());
    }
    if let Some(value) = spec.get("token_url")
        && (!oauth
            || !value.as_str().is_some_and(|s| {
                s.strip_prefix("https://").is_some_and(|rest| {
                    let host = rest.split(['/', '?']).next().unwrap_or_default();
                    !host.is_empty() && !host.contains(['@', ':'])
                }) && !s.contains(['#', '\\'])
                    && !s.contains(char::is_whitespace)
            }))
    {
        return Err("credential_types.token_url: expected a public HTTPS token endpoint".into());
    }
    // The host appends this path to each account's Service URL.
    if let Some(value) = spec.get("token_path")
        && (!oauth
            || spec.get("token_url").is_some()
            || spec.get("service_url").is_none()
            || !value.as_str().is_some_and(|s| {
                s.len() <= 256
                    && s.strip_prefix('/').is_some_and(|rest| {
                        rest.split('/').all(|part| {
                            !matches!(part, "" | "." | "..")
                                && part.bytes().all(|b| {
                                    b.is_ascii_alphanumeric()
                                        || matches!(b, b'-' | b'.' | b'_' | b'~')
                                })
                        })
                    })
            }))
    {
        return Err(
            "credential_types.token_path: expected a plain path below service_url, without token_url"
                .into(),
        );
    }
    Ok(())
}

/// Build one type and its binding. Supply the host policy separately in the manifest.
pub fn connection(spec: &Value) -> Result<Value, String> {
    let id = spec["id"].as_str().unwrap_or_default();
    let bindings = bindings(spec, &[id])?;
    for key in spec.as_object().unwrap().keys() {
        if !matches!(
            key.as_str(),
            "id" | "label"
                | "kind"
                | "kinds"
                | "origin"
                | "service_url"
                | "header"
                | "token_url"
                | "token_path"
                | "scope"
                | "test_path"
                | "fields"
                | "public_fields"
                | "expose"
                | "required"
        ) {
            return Err(format!(
                "credential_types.{key}: expected preset metadata only"
            ));
        }
    }
    let expose = spec
        .get("expose")
        .unwrap_or(&Value::Bool(false))
        .as_bool()
        .ok_or("credential_types.expose: expected boolean")?;
    if !help("label", &spec["label"]) {
        return Err("credential_types.label: expected a short plain-text label".into());
    }
    check_destination(spec)?;
    let kind = spec["kind"].as_str().unwrap_or_default();
    check_auth(spec, kind)?;
    let mut auth = json!({"kind":kind});
    let roles: &[(&str, &str, bool)] = match kind {
        "bearer" => &[("token", "Access token", true)],
        "header" if text(&spec["header"]) => {
            auth["name"] = spec["header"].clone();
            &[("value", "API key", true)]
        }
        "basic" => &[
            ("username", "Username", false),
            ("password", "Password", true),
        ],
        "oauth1" => &[
            ("consumer_key", "Consumer key", false),
            ("consumer_secret", "Consumer secret", true),
            ("token", "Access token", true),
            ("token_secret", "Access token secret", true),
        ],
        "oauth2_client_credentials" if text(&spec["token_url"]) || text(&spec["token_path"]) => {
            for key in ["token_url", "token_path"] {
                if let Some(value) = spec.get(key) {
                    auth[key] = value.clone();
                }
            }
            if let Some(scope) = spec.get("scope") {
                auth["scope"] = scope.clone();
            }
            &[
                ("client_id", "Client ID", false),
                ("client_secret", "Client secret", true),
            ]
        }
        _ => return Err("credential_types.auth: unsupported or incomplete preset".into()),
    };
    if let Some(input) = spec.get("fields") {
        let metadata = input
            .as_object()
            .ok_or("credential_types.fields: expected field metadata")?;
        for key in metadata.keys() {
            if !roles.iter().any(|(role, _, _)| role == key)
                && !(kind == "oauth1" && key == "signature_method")
            {
                return Err(format!("credential_types.fields.{key}: unknown role"));
            }
        }
    }
    let mut fields = vec![];
    let mut names = BTreeSet::new();
    for &(role, label, secret) in roles {
        let metadata = &spec["fields"][role];
        if spec["fields"].get(role).is_some()
            && !metadata
                .as_object()
                .is_some_and(|m| m.iter().all(|(k, v)| k == "name" && text(v) || help(k, v)))
        {
            return Err(format!(
                "credential_types.fields.{role}: expected field metadata"
            ));
        }
        let name =
            metadata["name"]
                .as_str()
                .unwrap_or(if role == "value" { "api_key" } else { role });
        if !field_name(name) || !names.insert(name) {
            return Err(format!(
                "credential_types.fields.{role}.name: invalid or duplicate name"
            ));
        }
        auth[role] = name.into();
        let mut field = json!({"name":name,"label":label,"secret":secret});
        if let Some(map) = metadata.as_object() {
            field.as_object_mut().unwrap().extend(map.clone());
        }
        fields.push(field);
    }
    // The signature method counts toward the host's limit of eight connection fields.
    let mut limit = 8;
    let method;
    if kind == "oauth1" {
        method = signature_method(spec["fields"].get("signature_method"))?;
        let name = method["name"].as_str().unwrap();
        if !field_name(name) || !names.insert(name) {
            return Err(
                "credential_types.fields.signature_method.name: invalid or duplicate name".into(),
            );
        }
        auth["signature_method"] = name.into();
        fields.push(method.clone());
        limit = 7;
    }
    if let Some(extra) = spec.get("public_fields") {
        for (index, field) in extra
            .as_array()
            .filter(|fields| fields.len() <= limit)
            .ok_or_else(|| {
                format!("credential_types.public_fields: expected at most {limit} fields")
            })?
            .iter()
            .enumerate()
        {
            let path = format!("credential_types.public_fields[{index}]");
            let name = field["name"].as_str().unwrap_or_default();
            if !field_name(name) || !names.insert(name) || !text(&field["label"]) {
                return Err(format!("{path}: expected unique public field metadata"));
            }
            for (key, value) in field.as_object().unwrap() {
                if !match key.as_str() {
                    "name" => true,
                    "required" => value.is_boolean(),
                    "default" => public_value(value, 1024),
                    "options" => value.as_array().is_some_and(|v| v.len() <= 32),
                    _ => help(key, value),
                } {
                    return Err(format!("{path}.{key}: expected public field metadata"));
                }
            }
            check_choices(&path, field)?;
            let mut field = field.clone();
            field["secret"] = false.into();
            fields.push(field);
        }
    }
    let mut definition =
        json!({"id":id,"label":spec["label"],"auth":auth,"fields":fields,"expose":expose});
    for key in ["origin", "service_url", "test_path"] {
        if let Some(v) = spec.get(key) {
            definition[key] = v.clone();
        }
    }
    Ok(json!({"credential_types":[definition],"credential_bindings":bindings}))
}
