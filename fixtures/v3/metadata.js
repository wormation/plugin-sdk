import { executionMetadata } from "@wormation/plugin-sdk/v3/metadata";

export const node = {
  descriptors: () => [{
    kind: "test.metadata", displayName: "Metadata", category: "Examples",
    description: "Read execution metadata", icon: "info", inputs: ["main"],
    outputs: ["main"], dynamicOutputs: false, automaticRetry: false,
    configSchema: '{"fields":[],"executionMetadata":true}', requires: ["expressions"],
  }],
  outputPorts: () => ["main"],
  execute() {
    const origin = { port: "main", index: 0 };
    const item = JSON.stringify(executionMetadata(origin));
    return { tag: "output", val: [{ tag: "item", val: { port: "main", item, origin } }] };
  },
};
