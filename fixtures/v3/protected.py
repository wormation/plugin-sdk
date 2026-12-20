import json

from wormation_plugin_sdk.v3.guest import host, node, types


@node.guest
class Secret:
    def descriptors(self):
        schema = dict(fields=[], requiredHttpCredential=True, protectedHttp="updateRepoSecret")
        return [types.Descriptor(
            "test.secret", "Update secret", "Examples", "Update one approved repository secret", "key",
            ["main"], ["main"], False, json.dumps(schema), False, [types.Capability.HTTP],
        )]

    def output_ports(self, kind, config):
        return ["main"]

    def execute(self, kind, context):
        url = "{baseUrl}/api/v1/repos/{owner}/{repo}/actions/secrets/{name}".format_map(json.loads(context.config))
        for _ in json.loads(context.inputs[0].items):
            host.http_fetch(host.HttpRequest("PUT", url, [], b"{}", 8192, 5000))
        return types.NodeResult_Output([])
