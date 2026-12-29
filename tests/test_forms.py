import json
import tomllib
import unittest
from pathlib import Path
from wormation_plugin_sdk import forms as f


class Forms(unittest.TestCase):
    def test_column_mapping(self):
        form = json.loads((Path(__file__).parents[1] / "fixtures/column-mapping.json").read_text())
        self.assertEqual(f.schema(form), form)
        form["fields"][1]["expression"] = False
        self.assertRaises(ValueError, f.schema, form)

    def test_declared_lookups(self):
        cases = json.loads((Path(__file__).parents[1] / "fixtures/declared-lookups.json").read_text())
        base = {"fields": cases["fields"]}
        for d in cases["valid"]:
            form = f.with_lookup(base, "id", d)
            self.assertEqual(form["lookups"]["id"], d)
            self.assertRaises(ValueError, f.with_lookup, form, "id", d)
        valid = cases["valid"][0]
        large = dict(base, httpBodyMiB=10)
        checked = f.with_lookup(large, "id", cases["publicMap"])
        self.assertRaises(ValueError, f.with_lookup, base, "id", cases["publicMap"])
        self.assertRaises(ValueError, f.with_lookup, checked, "project", valid)
        for change in cases["invalidPublicOverrides"]:
            self.assertRaises(ValueError, f.with_lookup, large, "id", {**cases["publicMap"], **change})
        shared = f.with_lookup(base, "first", cases["shared"])
        self.assertEqual(shared["lookups"]["first"], cases["shared"])
        for connection in cases["disjointConnections"]:
            f.with_lookup(shared, "second", {**cases["shared"], "connection": connection})
        for connection in cases["overlappingConnections"]:
            self.assertRaises(ValueError, f.with_lookup, shared, "second", {**cases["shared"], "connection": connection})
        for connection in cases["invalidConnections"]:
            self.assertRaises(ValueError, f.with_lookup, base, "first", {**cases["shared"], "connection": connection})
        for change in cases["invalidOverrides"]:
            self.assertRaises(ValueError, f.with_lookup, base, "id", {**valid, **change})
        for name in ("missing", "scope", "group"):
            self.assertRaises(ValueError, f.with_lookup, base, name, valid)
        self.assertRaises(ValueError, f.with_lookup, dict(base, protectedHttp={}), "id", valid)
        profile = f.lookup(cases["fields"][-1], "projects")
        self.assertRaises(ValueError, f.with_lookup, {"fields": cases["fields"][:-1]+[profile]}, "id", valid)

    def test_lookups(self):
        expected = json.loads((Path(__file__).parents[1] / "fixtures/lookups.json").read_text())
        fields = [
            f.lookup(f.identifier("repo", "Repository"), "repositories"),
            f.lookup(f.identifier("branch", "Branch"), "branches", "repo"),
        ]
        self.assertEqual(f.schema({"fields": fields}), expected)
        for invalid in [dict(lookup="/tokens"), dict(lookupParent="branch"), dict(type="number")]:
            with self.assertRaises(ValueError):
                f.schema({"fields": [fields[0], {**fields[1], **invalid}]})

    def test_choices(self):
        expected = json.loads((Path(__file__).parents[1] / "fixtures/choices.json").read_text())
        fields = [
            f.resource([f.option("issue", "Issues"), f.option("pull", "Pull requests")], default="issue"),
            f.searchable(f.depends_on(f.operation([
                f.dependent_option("list", "List", ["issue", "pull"]),
                f.dependent_option("open", "Open pull request", ["pull"], ["PR"]),
            ]), "resource")),
        ]
        self.assertEqual(f.schema({"fields": fields}), expected)
        for invalid in [dict(default="open"), dict(initial="open"), dict(dependsOn="operation"), dict(runtimeExpression=True)]:
            with self.assertRaises(ValueError):
                f.schema({"fields": [fields[0], {**fields[1], **invalid}]})

    def test_contract(self):
        fixture = json.loads((Path(__file__).parents[1] / "fixtures/forms.json").read_text())
        fields = [
            f.resource([f.option("issue", "Issue")]),
            f.operation([f.option("list", "List"), f.option("create", "Create")], default="list"),
            f.identifier("project", "Project", placeholder="group/project"),
            f.multiline("note", "Note", default=""),
            f.when(f.payload("body"), "operation", ["create"]),
            f.templates(f.query_parameters("query", default=[{"name": "tag", "value": "a"}, {"name": "tag", "value": "b"}])),
            f.toggle("all", "Return all pages", default=False),
            *f.paging([f.when(f.number("offset", "Offset", default=0, description="From 0 to 99."), "all", ["false"])], ["list"]),
        ]
        self.assertEqual(f.schema({"fields": fields}), fixture["descriptor"])
        for case in fixture["connections"] + fixture["oauth1"]:
            self.assertEqual(f.connection(case["input"]), case["expected"])
        self.assertEqual(f.connection(fixture["tokenPath"]["input"]), fixture["tokenPath"]["expected"])
        self.assertEqual(f.provider(fixture["provider"]["input"]), fixture["provider"]["expected"])
        fixtures = Path(__file__).parents[1] / "fixtures"
        self.assertEqual(tomllib.loads((fixtures / "forms.toml").read_text()),
                         {"hosts": ["api.github.com"], **fixture["connections"][0]["expected"]})
        self.assertEqual(tomllib.loads((fixtures / "provider.toml").read_text()), fixture["provider"]["expected"])
        for path, fields in fixture["reject"]:
            with self.assertRaises(ValueError) as err:
                f.schema({"fields": fields})
            self.assertEqual(str(err.exception).split(":")[0], path)
        with self.assertRaisesRegex(ValueError, "32 KiB"):
            f.schema({"fields": [], "note": "é" * 16384})
        for cases, base, build in (
            ("rejectConnection", fixture["connections"][0]["input"], f.connection),
            ("rejectTokenPath", fixture["tokenPath"]["input"], f.connection),
            ("rejectOauth1", fixture["oauth1"][0]["input"], f.connection),
            ("rejectProvider", fixture["provider"]["input"], f.provider),
        ):
            for path, changes in fixture[cases]:
                with self.assertRaises(ValueError) as err:
                    build({**base, **changes})
                self.assertEqual(str(err.exception).split(":")[0], path)
