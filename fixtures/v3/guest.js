import { nowMs } from "@wormation/plugin-sdk/v3";

export const node = {
  descriptors: () => [{
    kind: "example.clock", displayName: "Clock", category: "Examples",
    description: "Read execution time", icon: "clock", inputs: ["main"],
    outputs: ["main"], dynamicOutputs: false, configSchema: '{"fields":[]}',
    automaticRetry: false, requires: ["clock"],
  }],
  outputPorts: () => ["main"],
  execute: () => ({
    tag: "output",
    val: [{ tag: "item", val: {
      port: "main", item: JSON.stringify({ ms: Number(nowMs()) }),
      origin: { port: "main", index: 0 },
    } }],
  }),
};
