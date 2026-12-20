import json
import tomllib
import unittest
from pathlib import Path
from wormation_plugin_sdk import forms as f


class Forms(unittest.TestCase):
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
        for case in fixture["connections"]:
            self.assertEqual(f.connection(case["input"]), case["expected"])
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
            ("rejectProvider", fixture["provider"]["input"], f.provider),
        ):
            for path, changes in fixture[cases]:
                with self.assertRaises(ValueError) as err:
                    build({**base, **changes})
                self.assertEqual(str(err.exception).split(":")[0], path)
