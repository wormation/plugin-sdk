use wormation_plugin_sdk::guest_v3::{self as api, *};

struct Clock;

impl api::exports::wormation::node::node::Guest for Clock {
    fn descriptors() -> Vec<Descriptor> {
        vec![Descriptor {
            kind: "example.clock".into(),
            display_name: "Clock".into(),
            category: "Examples".into(),
            description: "Read execution time".into(),
            icon: "clock".into(),
            inputs: vec!["main".into()],
            outputs: vec!["main".into()],
            dynamic_outputs: false,
            config_schema: r#"{"fields":[]}"#.into(),
            automatic_retry: false,
            requires: vec![Capability::Clock],
        }]
    }

    fn output_ports(_: String, _: String) -> Vec<String> {
        vec!["main".into()]
    }

    fn execute(_: String, _: Context) -> Result<NodeResult, NodeError> {
        let ms = host::now_ms().map_err(NodeError::Execution)?;
        Ok(NodeResult::Output(vec![Outcome::Item(OutputItem {
            port: "main".into(),
            item: format!(r#"{{"ms":{ms}}}"#),
            origin: Some(Source {
                port: "main".into(),
                index: 0,
            }),
        })]))
    }
}

api::export_v3!(Clock with_types_in api);
