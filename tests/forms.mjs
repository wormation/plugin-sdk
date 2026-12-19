import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import * as f from "@wormation/plugin-sdk/forms";

const fixture = JSON.parse(readFileSync(new URL("../fixtures/forms.json", import.meta.url)));
const fields = [
  f.resource([f.option("issue", "Issue")]),
  f.operation([f.option("list", "List"), f.option("create", "Create")], { default: "list" }),
  f.identifier("project", "Project", { placeholder: "group/project" }),
  f.multiline("note", "Note", { default: "" }),
  f.when(f.payload("body"), "operation", ["create"]),
  f.templates(f.queryParameters("query", { default: [{ name: "tag", value: "a" }, { name: "tag", value: "b" }] })),
  f.toggle("all", "Return all pages", { default: false }),
  ...f.paging([f.when(f.number("offset", "Offset", { default: 0, description: "From 0 to 99." }), "all", ["false"])], ["list"]),
];
assert.deepEqual(f.schema({ fields }), fixture.descriptor);
for (const { input, expected } of fixture.connections) assert.deepEqual(f.connection(input), expected);
assert.deepEqual(f.provider(fixture.provider.input), fixture.provider.expected);
for (const [path, fields] of fixture.reject) assert.throws(() => f.schema({ fields }), err => err.message.startsWith(path + ":"));
assert.throws(() => f.schema({ fields: [], note: "é".repeat(16384) }), /32 KiB/);
for (const [path, changes] of fixture.rejectConnection) {
  assert.throws(() => f.connection({ ...fixture.connections[0].input, ...changes }), err => err.message.startsWith(path + ":"));
}
for (const [path, changes] of fixture.rejectProvider) {
  assert.throws(() => f.provider({ ...fixture.provider.input, ...changes }), err => err.message.startsWith(path + ":"));
}
