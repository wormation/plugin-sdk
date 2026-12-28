use wormation_plugin_sdk::guest_v3::{self as api, *};

struct Metadata;

impl api::exports::wormation::node::node::Guest for Metadata {
    fn descriptors() -> Vec<Descriptor> {
        vec![Descriptor {
            kind: "test.metadata".into(),
            display_name: "Metadata".into(),
            category: "Examples".into(),
            description: "Read execution metadata".into(),
            icon: "info".into(),
            inputs: vec!["main".into()],
            outputs: vec!["main".into()],
            dynamic_outputs: false,
            config_schema: r#"{"fields":[],"executionMetadata":true}"#.into(),
            automatic_retry: false,
            requires: vec![Capability::Expressions],
        }]
    }

    fn output_ports(_: String, _: String) -> Vec<String> {
        vec!["main".into()]
    }

    fn execute(_: String, _: Context) -> Result<NodeResult, NodeError> {
        let origin = Source {
            port: "main".into(),
            index: 0,
        };
        let data = execution_metadata(&origin).map_err(NodeError::Execution)?;
        let item = serde_json::json!({
            "adminUiUrl": data.admin_ui_url, "manual": data.manual, "timezone": data.timezone,
        });
        Ok(NodeResult::Output(vec![Outcome::Item(OutputItem {
            port: "main".into(),
            item: item.to_string(),
            origin: Some(origin),
        })]))
    }
}

api::export_v3!(Metadata with_types_in api);
