#![cfg(feature = "forms")]
use serde_json::{Value, json};
use wormation_plugin_sdk::forms::*;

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
    for case in fixture["connections"].as_array().unwrap() {
        assert_eq!(connection(&case["input"]).unwrap(), case["expected"]);
    }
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
        ("rejectProvider", &fixture["provider"]["input"], provider),
    ] {
        for case in fixture[cases].as_array().unwrap() {
            let mut bad = base.clone();
            bad.as_object_mut()
                .unwrap()
                .extend(case[1].as_object().unwrap().clone());
            let error = build(&bad).unwrap_err();
            assert_eq!(error.split(':').next(), case[0].as_str());
        }
    }
}
