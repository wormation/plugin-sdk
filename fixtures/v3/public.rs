use serde_json::json;
use wormation_plugin_sdk::forms::with_lookup;
use wormation_plugin_sdk::guest_v3::{self as api, *};

struct Public;

impl api::exports::wormation::node::node::Guest for Public {
    fn descriptors() -> Vec<Descriptor> {
        let form = with_lookup(
            json!({"fields":[{"name":"id","label":"Entry","type":"string"}]}),
            "id",
            json!({"publicHost":"feeds.example","path":"/entries","items":"/data",
                   "mapValues":true,"label":["/title"],"value":"/id"}),
        )
        .unwrap();
        vec![Descriptor {
            kind: "test.public".into(),
            display_name: "Public entry".into(),
            category: "Examples".into(),
            description: "Choose an entry without a connection".into(),
            icon: "list".into(),
            inputs: vec!["main".into()],
            outputs: vec!["main".into()],
            dynamic_outputs: false,
            config_schema: form.to_string(),
            automatic_retry: false,
            requires: vec![Capability::BinaryDownload],
        }]
    }

    fn output_ports(_: String, _: String) -> Vec<String> {
        vec!["main".into()]
    }

    fn execute(_: String, _: Context) -> Result<NodeResult, NodeError> {
        Ok(NodeResult::Output(vec![]))
    }
}

api::export_v3!(Public with_types_in api);
