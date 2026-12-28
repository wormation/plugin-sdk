import json

from wormation_plugin_sdk.v3.guest import node, types
from wormation_plugin_sdk.v3.metadata import execution_metadata


@node.guest
class Metadata:
    def descriptors(self):
        return [types.Descriptor(
            "test.metadata", "Metadata", "Examples", "Read execution metadata", "info",
            ["main"], ["main"], False, '{"fields":[],"executionMetadata":true}',
            False, [types.Capability.EXPRESSIONS],
        )]

    def output_ports(self, kind, config):
        return ["main"]

    def execute(self, kind, context):
        origin = types.Source("main", 0)
        item = types.OutputItem("main", json.dumps(execution_metadata(origin)), origin)
        return types.NodeResult_Output([types.Outcome_Item(item)])
