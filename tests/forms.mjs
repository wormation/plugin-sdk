import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import * as f from "@wormation/plugin-sdk/forms";

const fixture = JSON.parse(readFileSync(new URL("../fixtures/forms.json", import.meta.url)));
const columns = JSON.parse(readFileSync(new URL("../fixtures/column-mapping.json", import.meta.url)));
assert.deepEqual(f.schema(columns), columns);
columns.fields[1].expression = false;
assert.throws(() => f.schema(columns));
const lookups = JSON.parse(readFileSync(new URL("../fixtures/lookups.json", import.meta.url)));
const cases = JSON.parse(readFileSync(new URL("../fixtures/declared-lookups.json", import.meta.url)));
const base = {fields: cases.fields};
const large = {...base, httpBodyMiB:10};
const checkedPublic = f.withLookup(large, "id", cases.publicMap);
assert.throws(() => f.withLookup(base, "id", cases.publicMap));
assert.throws(() => f.withLookup(checkedPublic, "project", cases.valid[0]));
for (const change of cases.invalidPublicOverrides) {
  assert.throws(() => f.withLookup(large, "id", {...cases.publicMap, ...change}));
}
for (const d of cases.valid) {
  const form = f.withLookup(base, "id", d);
  assert.deepEqual(form.lookups.id, d);
  assert.throws(() => f.withLookup(form, "id", d));
}
const shared = f.withLookup(base, "first", cases.shared);
assert.deepEqual(shared.lookups.first, cases.shared);
for (const connection of cases.disjointConnections) f.withLookup(shared, "second", {...cases.shared, connection});
for (const connection of cases.overlappingConnections) {
  assert.throws(() => f.withLookup(shared, "second", {...cases.shared, connection}));
}
for (const connection of cases.invalidConnections) {
  assert.throws(() => f.withLookup(base, "first", {...cases.shared, connection}), /lookups\.first:/);
}
for (const change of cases.invalidOverrides) {
  assert.throws(() => f.withLookup(base, "id", {...cases.valid[0], ...change}));
}
for (const field of ["missing","scope","group"]) assert.throws(() => f.withLookup(base, field, cases.valid[0]));
assert.throws(() => f.withLookup({...base, protectedHttp:{}}, "id", cases.valid[0]));
assert.throws(() => f.withLookup({fields: [...cases.fields.slice(0,-1),f.lookup(cases.fields.at(-1),"projects")]}, "id", cases.valid[0]));
assert.deepEqual(f.schema({fields: [
  f.lookup(f.identifier("repo", "Repository"), "repositories"),
  f.lookup(f.identifier("branch", "Branch"), "branches", "repo"),
]}), lookups);
for (const invalid of [{lookup: "/tokens"}, {lookupParent: "branch"}, {type: "number"}]) {
  assert.throws(() => f.schema({fields: [lookups.fields[0], {...lookups.fields[1], ...invalid}]}));
}
const choices = JSON.parse(readFileSync(new URL("../fixtures/choices.json", import.meta.url)));
assert.deepEqual(f.schema({fields: [
  f.resource([f.option("issue", "Issues"), f.option("pull", "Pull requests")], {default: "issue"}),
  f.searchable(f.dependsOn(f.operation([
    f.dependentOption("list", "List", ["issue", "pull"]),
    f.dependentOption("open", "Open pull request", ["pull"], ["PR"]),
  ]), "resource")),
]}), choices);
for (const invalid of [{default: "open"}, {initial: "open"}, {dependsOn: "operation"}, {runtimeExpression: true}]) {
  assert.throws(() => f.schema({fields: [choices.fields[0], {...choices.fields[1], ...invalid}]}));
}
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
for (const { input, expected } of fixture.oauth1) assert.deepEqual(f.connection(input), expected);
assert.deepEqual(f.connection(fixture.tokenPath.input), fixture.tokenPath.expected);
assert.deepEqual(f.provider(fixture.provider.input), fixture.provider.expected);
for (const [path, fields] of fixture.reject) assert.throws(() => f.schema({ fields }), err => err.message.startsWith(path + ":"));
assert.throws(() => f.schema({ fields: [], note: "é".repeat(16384) }), /32 KiB/);
for (const [path, changes] of fixture.rejectConnection) {
  assert.throws(() => f.connection({ ...fixture.connections[0].input, ...changes }), err => err.message.startsWith(path + ":"));
}
for (const [path, changes] of fixture.rejectTokenPath) {
  assert.throws(() => f.connection({ ...fixture.tokenPath.input, ...changes }), err => err.message.startsWith(path + ":"));
}
for (const [path, changes] of fixture.rejectOauth1) {
  assert.throws(() => f.connection({ ...fixture.oauth1[0].input, ...changes }), err => err.message.startsWith(path + ":"));
}
for (const [path, changes] of fixture.rejectProvider) {
  assert.throws(() => f.provider({ ...fixture.provider.input, ...changes }), err => err.message.startsWith(path + ":"));
}
