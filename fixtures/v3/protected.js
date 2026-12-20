import { httpFetch } from "@wormation/plugin-sdk/v3";

export const node = {
  descriptors: () => [{
    kind: "test.secret", displayName: "Update secret", category: "Examples",
    description: "Update one approved repository secret", icon: "key",
    inputs: ["main"], outputs: ["main"], dynamicOutputs: false,
    configSchema: JSON.stringify({fields: [], requiredHttpCredential: true, protectedHttp: "updateRepoSecret"}),
    automaticRetry: false, requires: ["http"],
  }],
  outputPorts: () => ["main"],
  execute: (_, context) => {
    const {baseUrl, owner, repo, name} = JSON.parse(context.config);
    for (const _item of JSON.parse(context.inputs[0].items)) {
      httpFetch({method: "PUT", url: `${baseUrl}/api/v1/repos/${owner}/${repo}/actions/secrets/${name}`,
        headers: [], body: new Uint8Array([123, 125]), maxResponseBytes: 8192, timeoutMs: 5000});
    }
    return {tag: "output", val: []};
  },
};
