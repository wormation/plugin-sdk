#![cfg(feature = "forms")]
use serde_json::{Value, json};
use wormation_plugin_sdk::forms::*;

#[test]
fn column_mapping() {
    let mut form: Value =
        serde_json::from_str(include_str!("../fixtures/column-mapping.json")).unwrap();
    assert_eq!(schema(form.clone()).unwrap(), form);
    form["fields"][1]["expression"] = json!(false);
    assert!(schema(form).is_err());
}

#[test]
fn declared_lookups() {
    let cases: Value =
        serde_json::from_str(include_str!("../fixtures/declared-lookups.json")).unwrap();
    let base = json!({"fields": cases["fields"]});
    for d in cases["valid"].as_array().unwrap() {
        let form = with_lookup(base.clone(), "id", d.clone()).unwrap();
        assert_eq!(form["lookups"]["id"], *d);
        assert!(with_lookup(form, "id", d.clone()).is_err());
    }
    let valid = &cases["valid"][0];
    let public = &cases["publicMap"];
    assert!(with_lookup(base.clone(), "id", public.clone()).is_err());
    let large = json!({"fields":cases["fields"],"httpBodyMiB":10});
    let checked = with_lookup(large.clone(), "id", public.clone()).unwrap();
    assert!(with_lookup(checked, "project", valid.clone()).is_err());
    for change in cases["invalidPublicOverrides"].as_array().unwrap() {
        let mut d = public.clone();
        d.as_object_mut()
            .unwrap()
            .extend(change.as_object().unwrap().clone());
        assert!(with_lookup(large.clone(), "id", d).is_err(), "{change}");
    }
    let route = |connection: &Value| {
        let mut d = cases["shared"].clone();
        d["connection"] = connection.clone();
        d
    };
    let shared = with_lookup(base.clone(), "first", cases["shared"].clone()).unwrap();
    assert_eq!(shared["lookups"]["first"], cases["shared"]);
    for c in cases["disjointConnections"].as_array().unwrap() {
        with_lookup(shared.clone(), "second", route(c)).unwrap();
    }
    for c in cases["overlappingConnections"].as_array().unwrap() {
        assert!(
            with_lookup(shared.clone(), "second", route(c)).is_err(),
            "{c}"
        );
    }
    for c in cases["invalidConnections"].as_array().unwrap() {
        assert!(with_lookup(base.clone(), "first", route(c)).is_err(), "{c}");
    }
    for change in cases["invalidOverrides"].as_array().unwrap() {
        let mut d = valid.clone();
        d.as_object_mut()
            .unwrap()
            .extend(change.as_object().unwrap().clone());
        assert!(with_lookup(base.clone(), "id", d).is_err(), "{change}");
    }
    for target in ["missing", "scope", "group"] {
        assert!(with_lookup(base.clone(), target, valid.clone()).is_err());
    }
    let mut profile = base.clone();
    profile["fields"][5]["lookup"] = json!("projects");
    assert!(with_lookup(profile, "id", valid.clone()).is_err());
    let mut protected = base;
    protected["protectedHttp"] = json!({});
    assert!(with_lookup(protected, "id", valid.clone()).is_err());
}

#[test]
fn lookups() {
    let expected: Value = serde_json::from_str(include_str!("../fixtures/lookups.json")).unwrap();
    let fields = [
        Field::identifier("repo", "Repository")
            .lookup("repositories", None)
            .render(),
        Field::identifier("branch", "Branch")
            .lookup("branches", Some("repo"))
            .render(),
    ];
    assert_eq!(schema(json!({"fields": fields})).unwrap(), expected);
    for (key, value) in [
        ("lookup", "/tokens"),
        ("lookupParent", "branch"),
        ("type", "number"),
    ] {
        let mut bad = expected.clone();
        bad["fields"][1][key] = json!(value);
        assert!(schema(bad).is_err());
    }
}

#[test]
fn choices() {
    let expected: Value = serde_json::from_str(include_str!("../fixtures/choices.json")).unwrap();
    let fields = [
        Field::resource(vec![
            option("issue", "Issues"),
            option("pull", "Pull requests"),
        ])
        .default_value("issue")
        .render(),
        Field::operation(vec![
            dependent_option("list", "List", &["issue", "pull"], &[]),
            dependent_option("open", "Open pull request", &["pull"], &["PR"]),
        ])
        .searchable()
        .depends_on("resource")
        .render(),
    ];
    assert_eq!(schema(json!({"fields":fields})).unwrap(), expected);
    for (key, value) in [
        ("default", json!("open")),
        ("initial", json!("open")),
        ("dependsOn", json!("operation")),
        ("runtimeExpression", json!(true)),
    ] {
        let mut bad = expected.clone();
        bad["fields"][1][key] = value;
        assert!(schema(bad).is_err());
    }
}

#[test]
fn common_contract() {
    let fixture: Value = serde_json::from_str(include_str!("../fixtures/forms.json")).unwrap();
    let mut fields = vec![
        Field::resource(vec![option("issue", "Issue")]).render(),
        Field::operation(vec![option("list", "List"), option("create", "Create")])
            .default_value("list")
            .render(),
        Field::identifier("project", "Project")
            .placeholder("group/project")
            .render(),
        Field::multiline("note", "Note").default_value("").render(),
        Field::payload("body")
            .when("operation", &["create"])
            .render(),
        Field::query_parameters("query")
            .templates()
            .default_value(json!([{"name":"tag","value":"a"},{"name":"tag","value":"b"}]))
            .render(),
        Field::switch("all", "Return all pages")
            .default_value(false)
            .render(),
    ];
    fields.extend(paging(
        vec![
            Field::number("offset", "Offset")
                .default_value(0)
                .description("From 0 to 99.")
                .when("all", &["false"]),
        ],
        &["list"],
    ));
    assert_eq!(
        schema(json!({"fields":fields})).unwrap(),
        fixture["descriptor"]
    );
    for case in ["connections", "oauth1"]
        .iter()
        .flat_map(|key| fixture[key].as_array().unwrap())
    {
        assert_eq!(connection(&case["input"]).unwrap(), case["expected"]);
    }
    assert_eq!(
        connection(&fixture["tokenPath"]["input"]).unwrap(),
        fixture["tokenPath"]["expected"]
    );
    assert_eq!(
        provider(&fixture["provider"]["input"]).unwrap(),
        fixture["provider"]["expected"]
    );
    for case in fixture["reject"].as_array().unwrap() {
        let err = schema(json!({"fields":case[1]})).unwrap_err();
        assert_eq!(err.split(':').next(), case[0].as_str());
    }
    assert!(schema(json!({"fields":[],"note":"é".repeat(16384)})).is_err());
    for (cases, base, build) in [
        (
            "rejectConnection",
            &fixture["connections"][0]["input"],
            connection as fn(&Value) -> Result<Value, String>,
        ),
        (
            "rejectTokenPath",
            &fixture["tokenPath"]["input"],
            connection,
        ),
        ("rejectOauth1", &fixture["oauth1"][0]["input"], connection),
        ("rejectProvider", &fixture["provider"]["input"], provider),
    ] {
        for case in fixture[cases].as_array().unwrap() {
            let mut bad = base.clone();
            bad.as_object_mut()
                .unwrap()
                .extend(case[1].as_object().unwrap().clone());
            let error = build(&bad).unwrap_err();
            assert_eq!(error.split(':').next(), case[0].as_str(), "{case}");
        }
    }
}

#[test]
fn callback_triggers_keep_the_host_declaration() {
    let example = json!({"object_type":"activity","object_id":1,"owner_id":2,
        "subscription_id":3,"aspect_type":"create","event_time":4});
    let form = json!({"fields":[
        Field::text("applicationId", "Application ID").render(),
        Field::text("accountId", "Account ID").render(),
        Field::text("changes", "Changes").render(),
    ]});
    let form = CallbackTrigger::hub_json("applicationId", "/subscription_id", example.clone())
        .account("/owner_id", "accountId")
        .integer_ids()
        .positive(&["/object_id"])
        .require(vec![event_in("/object_type", vec!["activity"])])
        .select("/aspect_type", "changes", &["create", "delete"])
        .revoke("/event_time", vec![event_same("/object_id", "/owner_id")])
        .add_to(form);
    assert_eq!(
        schema(form).unwrap()["callbackTrigger"],
        json!({
            "challenge":"hub-json",
            "app":{"field":"applicationId","integer":true},
            "source":"/subscription_id",
            "account":{"event":"/owner_id","field":"accountId","integer":true},
            "positive":["/object_id"],
            "require":[{"event":"/object_type","in":["activity"]}],
            "select":[{"event":"/aspect_type","field":"changes","in":["create","delete"]}],
            "revoke":{"time":"/event_time","when":[{"event":"/object_id","same":"/owner_id"}]},
            "example":example,
        })
    );
}
