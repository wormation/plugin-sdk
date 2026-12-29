use serde_json::json;
use wormation_plugin_sdk::forms::with_lookup;
use wormation_plugin_sdk::guest_v3::{self as api, *};

struct Signed;

impl api::exports::wormation::node::node::Guest for Signed {
    fn descriptors() -> Vec<Descriptor> {
        let form = with_lookup(
            json!({"fields":[
                {"name":"resource","label":"Resource","type":"select","runtimeExpression":false,
                 "default":"product","options":[{"value":"product","label":"Product"}]},
                {"name":"id","label":"Product","type":"string"}]}),
            "products",
            json!({"target":"id","connection":["token","oauth1"],"when":{"resource":["product"]},
                   "path":"/rest/V1/products","items":"/items","label":["/name"],"value":"/sku"}),
        )
        .unwrap();
        vec![Descriptor {
            kind: "shop.orders".into(),
            display_name: "Signed request".into(),
            category: "Examples".into(),
            description: "Share a picker between two connection types".into(),
            icon: "list".into(),
            inputs: vec!["main".into()],
            outputs: vec!["main".into()],
            dynamic_outputs: false,
            config_schema: form.to_string(),
            automatic_retry: false,
            requires: vec![Capability::Http],
        }]
    }

    fn output_ports(_: String, _: String) -> Vec<String> {
        vec!["main".into()]
    }

    fn execute(_: String, _: Context) -> Result<NodeResult, NodeError> {
        Ok(NodeResult::Output(vec![]))
    }
}

api::export_v3!(Signed with_types_in api);
