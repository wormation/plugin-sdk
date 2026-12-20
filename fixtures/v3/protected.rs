use wormation_plugin_sdk::guest_v3::{self as api, *};

struct Secret;
impl api::exports::wormation::node::node::Guest for Secret {
    fn descriptors() -> Vec<Descriptor> {
        vec![Descriptor {
            kind: "test.secret".into(),
            display_name: "Update secret".into(),
            category: "Examples".into(),
            description: "Update one approved repository secret".into(),
            icon: "key".into(),
            inputs: vec!["main".into()],
            outputs: vec!["main".into()],
            dynamic_outputs: false,
            config_schema:
                r#"{"fields":[],"requiredHttpCredential":true,"protectedHttp":"updateRepoSecret"}"#
                    .into(),
            automatic_retry: false,
            requires: vec![Capability::Http],
        }]
    }
    fn output_ports(_: String, _: String) -> Vec<String> {
        vec!["main".into()]
    }
    fn execute(_: String, ctx: Context) -> Result<NodeResult, NodeError> {
        let target: serde_json::Value = serde_json::from_str(&ctx.config).unwrap();
        let get = |key: &str| target[key].as_str().unwrap();
        let request = host::HttpRequest {
            url: format!(
                "{}/api/v1/repos/{}/{}/actions/secrets/{}",
                get("baseUrl"),
                get("owner"),
                get("repo"),
                get("name")
            ),
            method: "PUT".into(),
            headers: vec![],
            body: Some(b"{}".to_vec()),
            max_response_bytes: 8192,
            timeout_ms: 5000,
        };
        for _ in serde_json::from_str::<Vec<serde_json::Value>>(&ctx.inputs[0].items).unwrap() {
            host::http_fetch(&request).map_err(NodeError::Execution)?;
        }
        Ok(NodeResult::Output(vec![]))
    }
}
api::export_v3!(Secret with_types_in api);
