//! Build ordinary descriptor JSON. No WIT imports or host calls are required.
use serde_json::{Value, json};
use std::collections::{BTreeMap, BTreeSet};

mod connections;
mod lookup_schema;
pub use connections::{connection, provider};

/// Add a service lookup and validate it with the complete form.
pub fn with_lookup(mut form: Value, field: &str, declaration: Value) -> Result<Value, String> {
    let object = form.as_object_mut().ok_or("expected a form")?;
    let routes = object
        .entry("lookups")
        .or_insert_with(|| json!({}))
        .as_object_mut()
        .ok_or("lookups: expected an object")?;
    if routes.insert(field.into(), declaration).is_some() {
        return Err(format!("lookups.{field}: duplicate declaration"));
    }
    schema(form)
}

pub fn option(value: &str, label: &str) -> Value {
    json!({"value":value,"label":label})
}

pub fn dependent_option(value: &str, label: &str, parents: &[&str], aliases: &[&str]) -> Value {
    let mut choice = option(value, label);
    choice["parents"] = json!(parents);
    if !aliases.is_empty() {
        choice["aliases"] = json!(aliases);
    }
    choice
}

/// A field being authored. Use `render` to mix it with existing JSON fields.
pub struct Field(Value);

macro_rules! input {
    ($name:ident, $kind:literal) => {
        pub fn $name(name: &str, label: &str) -> Self {
            Self::new(name, label, $kind)
        }
    };
}

impl Field {
    pub fn new(name: &str, label: &str, kind: &str) -> Self {
        Self(json!({"name":name,"label":label,"type":kind}))
    }

    input!(text, "string");
    input!(multiline, "text");
    input!(code, "code");
    input!(number, "number");
    input!(switch, "boolean");
    input!(pairs, "keyValue");

    pub fn identifier(name: &str, label: &str) -> Self {
        Self::text(name, label).required(true)
    }
    pub fn payload(name: &str) -> Self {
        Self::code(name, "JSON payload")
    }
    pub fn query_parameters(name: &str) -> Self {
        Self::pairs(name, "Query parameters")
    }
    pub fn select(name: &str, label: &str, options: Vec<Value>) -> Self {
        Self::new(name, label, "select").options(options)
    }
    pub fn operation(options: Vec<Value>) -> Self {
        Self::select("operation", "Operation", options).runtime_expression(false)
    }
    pub fn resource(options: Vec<Value>) -> Self {
        Self::select("resource", "Resource", options).runtime_expression(false)
    }
    pub fn searchable(mut self) -> Self {
        self.0["searchable"] = true.into();
        self
    }
    /// Optional worker lookup. The field still accepts a manually entered value.
    pub fn lookup(mut self, profile: &str, parent: Option<&str>) -> Self {
        self.0["lookup"] = profile.into();
        if let Some(key) = parent {
            self.0["lookupParent"] = key.into();
        }
        self
    }
    pub fn depends_on(mut self, parent: &str) -> Self {
        self.0["dependsOn"] = parent.into();
        self.runtime_expression(false)
    }
    pub fn name(&self) -> &str {
        self.0["name"].as_str().unwrap()
    }
    pub fn label(mut self, label: &str) -> Self {
        self.0["label"] = label.into();
        self
    }
    pub fn options(mut self, options: Vec<Value>) -> Self {
        self.0["options"] = options.into();
        self
    }
    pub fn default_value(mut self, value: impl Into<Value>) -> Self {
        self.0["default"] = value.into();
        self
    }
    pub fn required(mut self, required: bool) -> Self {
        self.0["required"] = required.into();
        self
    }
    pub fn description(mut self, text: &str) -> Self {
        self.0["description"] = text.into();
        self
    }
    pub fn placeholder(mut self, text: &str) -> Self {
        self.0["placeholder"] = text.into();
        self
    }
    pub fn runtime_expression(mut self, enabled: bool) -> Self {
        self.0["runtimeExpression"] = enabled.into();
        self
    }
    pub fn templates(mut self) -> Self {
        self.0["expression"] = true.into();
        if self.0["type"] == "keyValue" {
            self.0["templateKeyValues"] = true.into();
        }
        self
    }
    pub fn when(mut self, key: &str, values: &[&str]) -> Self {
        self.0["showIf"][key] = json!(values);
        self
    }
    pub fn render(self) -> Value {
        self.0
    }
}

/// Keep service-specific paging keys, types, descriptions and defaults.
pub fn paging(fields: Vec<Field>, operations: &[&str]) -> Vec<Value> {
    fields
        .into_iter()
        .map(|f| f.when("operation", operations).render())
        .collect()
}

/// An event field that equals one of these values.
pub fn event_in(event: &str, values: impl Into<Value>) -> Value {
    json!({"event":event,"in":values.into()})
}

/// An event field that equals another event field.
pub fn event_same(event: &str, other: &str) -> Value {
    json!({"event":event,"same":other})
}

/// Lets the host start runs from a service's callback. Event fields are JSON
/// Pointers. Requires protocol 0.3.0 and `callback-trigger` in the manifest.
pub struct CallbackTrigger(Value);

impl CallbackTrigger {
    /// For services that check the address with `hub.challenge`. `source` holds
    /// the subscription ID. `example` must be an event that starts a run.
    pub fn hub_json(app_field: &str, source: &str, example: Value) -> Self {
        Self(json!({
            "challenge":"hub-json",
            "app":{"field":app_field},
            "source":source,
            "example":example,
        }))
    }
    /// The event field and the setting that identify the linked account.
    pub fn account(mut self, event: &str, field: &str) -> Self {
        self.0["account"] = json!({"event":event,"field":field});
        self
    }
    /// Accept only positive whole numbers as application and account IDs.
    /// Call this after `account`.
    pub fn integer_ids(mut self) -> Self {
        self.0["app"]["integer"] = true.into();
        self.0["account"]["integer"] = true.into();
        self
    }
    pub fn positive(mut self, events: &[&str]) -> Self {
        self.0["positive"] = json!(events);
        self
    }
    pub fn require(mut self, conditions: Vec<Value>) -> Self {
        self.0["require"] = conditions.into();
        self
    }
    /// Compare an event field with a comma-separated setting.
    pub fn select(mut self, event: &str, field: &str, choices: &[&str]) -> Self {
        self.0["select"] = json!([{"event":event,"field":field,"in":choices}]);
        self
    }
    /// Events that withdraw access. `time` holds Unix seconds.
    pub fn revoke(mut self, time: &str, when: Vec<Value>) -> Self {
        self.0["revoke"] = json!({"time":time,"when":when});
        self
    }
    /// Add the declaration to a form object, before calling `schema`.
    pub fn add_to(self, mut form: Value) -> Value {
        form["callbackTrigger"] = self.0;
        form
    }
}

fn text(value: &Value) -> bool {
    value.as_str().is_some_and(|s| !s.trim().is_empty())
}

/// Validate the complete object, including any additional descriptor metadata.
pub fn schema(schema: Value) -> Result<Value, String> {
    lookup_schema::validate(&schema)?;
    let fields = schema["fields"]
        .as_array()
        .ok_or("fields: expected an array")?;
    let mut dependencies = BTreeMap::new();
    for (i, field) in fields.iter().enumerate() {
        let name = field["name"].as_str().unwrap_or_default();
        let path = format!("fields[{i}]");
        if !text(&field["name"])
            || matches!(name, "credential" | "$expressions")
            || dependencies.contains_key(name)
        {
            return Err(format!("{path}.name: empty, reserved or duplicate key"));
        }
        if !text(&field["label"]) {
            return Err(format!("{path}.label: expected text"));
        }
        for key in [
            "required",
            "runtimeExpression",
            "expression",
            "templateKeyValues",
            "searchable",
        ] {
            if field.get(key).is_some_and(|v| !v.is_boolean()) {
                return Err(format!("{path}.{key}: expected boolean"));
            }
        }
        for key in ["description", "placeholder"] {
            if field.get(key).is_some_and(|v| !v.is_string()) {
                return Err(format!("{path}.{key}: expected text"));
            }
        }
        let kind = field["type"].as_str().unwrap_or_default();
        if !matches!(
            kind,
            "string" | "text" | "code" | "number" | "boolean" | "select" | "keyValue"
        ) {
            return Err(format!("{path}.type: unsupported control"));
        }
        if field.get("lookup").is_some() || field.get("lookupParent").is_some() {
            let valid = match field["lookup"].as_str() {
                Some("repositories" | "projects") => field.get("lookupParent").is_none(),
                Some("branches" | "labels" | "labelIds") => fields[..i]
                    .iter()
                    .any(|f| f["name"] == field["lookupParent"] && f["type"] == "string"),
                _ => false,
            };
            if kind != "string" || !valid {
                return Err(format!("{path}.lookup: invalid profile or parent"));
            }
        }
        let mut choices = BTreeSet::new();
        let parent = if let Some(key) = field.get("dependsOn") {
            let literal = |f: &Value| {
                f["type"] == "select" && f["runtimeExpression"] == false && f["expression"] != true
            };
            Some(
                fields[..i]
                    .iter()
                    .find(|f| f["name"] == *key && literal(f) && literal(field))
                    .ok_or_else(|| {
                        format!("{path}.dependsOn: expected preceding literal select")
                    })?,
            )
        } else {
            None
        };
        if kind != "select" && field.get("searchable").is_some() {
            return Err(format!("{path}.searchable: expected select"));
        }
        if kind == "select" {
            let options = field["options"]
                .as_array()
                .filter(|v| !v.is_empty())
                .ok_or_else(|| format!("{path}.options: expected choices"))?;
            for (j, choice) in options.iter().enumerate() {
                if !text(&choice["label"])
                    || !choice["value"].as_str().is_some_and(|v| choices.insert(v))
                {
                    return Err(format!("{path}.options[{j}]: invalid or duplicate choice"));
                }
                let selected = field.get("default") == Some(&choice["value"]);
                let initial =
                    field.get("initial").or_else(|| field.get("default")) == Some(&choice["value"]);
                if choice
                    .get("disabled")
                    .is_some_and(|d| !d.is_boolean() || ((selected || initial) && d == true))
                    || choice.get("aliases").is_some_and(|a| {
                        !a.as_array().is_some_and(|items| {
                            items.len() <= 8
                                && items
                                    .iter()
                                    .all(|s| text(s) && s.as_str().unwrap().len() <= 64)
                        })
                    })
                {
                    return Err(format!("{path}.options[{j}]: invalid choice metadata"));
                }
                if let Some(parent) = parent {
                    let valid = choice["parents"].as_array().is_some_and(|keys| {
                        !keys.is_empty()
                            && keys.iter().all(|key| {
                                parent["options"]
                                    .as_array()
                                    .unwrap()
                                    .iter()
                                    .any(|o| o["value"] == *key)
                            })
                            && (!selected || keys.contains(&parent["default"]))
                            && (!initial
                                || keys
                                    .contains(parent.get("initial").unwrap_or(&parent["default"])))
                    });
                    if !valid {
                        return Err(format!("{path}.options[{j}].parents: incompatible parent"));
                    }
                } else if choice.get("parents").is_some() {
                    return Err(format!("{path}.options[{j}].parents: missing dependsOn"));
                }
            }
            if field
                .get("initial")
                .is_some_and(|v| !v.as_str().is_some_and(|s| choices.contains(s)))
            {
                return Err(format!("{path}.initial: invalid choice"));
            }
        } else if field.get("options").is_some() {
            return Err(format!("{path}.options: expected select"));
        }
        if let Some(value) = field.get("default") {
            let valid = match kind {
                "select" => value.as_str().is_some_and(|v| choices.contains(v)),
                "string" | "text" | "code" => value.is_string(),
                "boolean" => value.is_boolean(),
                "number" => value.is_number(),
                "keyValue" => value.as_array().is_some_and(|rows| {
                    rows.iter()
                        .all(|row| row["name"].is_string() && row["value"].is_string())
                }),
                _ => false,
            };
            if !valid {
                return Err(format!("{path}.default: invalid value for {kind}"));
            }
        }
        let mut refs = vec![];
        if let Some(parent) = parent {
            refs.push(parent["name"].as_str().unwrap());
        }
        if let Some(show) = field.get("showIf") {
            let conditions = show
                .as_object()
                .filter(|m| !m.is_empty())
                .ok_or_else(|| format!("{path}.showIf: expected conditions"))?;
            for (key, values) in conditions {
                if !values
                    .as_array()
                    .is_some_and(|v| !v.is_empty() && v.iter().all(Value::is_string))
                {
                    return Err(format!("{path}.showIf.{key}: expected string values"));
                }
                refs.push(key.as_str());
            }
        }
        dependencies.insert(name, (i, refs));
    }
    // Remove resolved fields in rounds to avoid recursion on untrusted chains.
    let names: BTreeSet<_> = dependencies.keys().copied().collect();
    for (i, refs) in dependencies.values() {
        for key in refs {
            if !names.contains(key) {
                return Err(format!("fields[{i}].showIf.{key}: unknown field"));
            }
        }
    }
    let mut resolved = BTreeSet::new();
    while !dependencies.is_empty() {
        let before = dependencies.len();
        dependencies.retain(|name, (_, refs)| {
            if refs.iter().all(|key| resolved.contains(key)) {
                resolved.insert(*name);
                false
            } else {
                true
            }
        });
        if before == dependencies.len() {
            let (i, _) = dependencies.values().min_by_key(|(i, _)| i).unwrap();
            return Err(format!("fields[{i}].showIf: cyclic dependency"));
        }
    }
    if schema.to_string().len() > 32768 {
        return Err("fields: schema exceeds 32 KiB".into());
    }
    Ok(schema)
}
