"""Offline command tests. Intercept HTTP before any network access."""

import io
import json
import os
import stat
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit

import homebox


ITEM = "11111111-1111-4111-8111-111111111111"
DEST = "22222222-2222-4222-8222-222222222222"
PATH = "/entities/" + ITEM
KEY = "synthetic-test-value"


class OfflineWrites(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.config = Path(temp.name) / "config.json"
        env = patch.dict(os.environ, {"HOMEBOX_URL": "https://homebox.invalid", "HOMEBOX_API_KEY": KEY,
                                      "HOMEBOX_CONFIG": str(self.config)}, clear=True)
        env.start()
        self.addCleanup(env.stop)
        http = patch.object(homebox.urllib.request, "urlopen", side_effect=self.respond)
        self.http = http.start()
        self.addCleanup(http.stop)
        self.calls = []
        self.detail = {"id": ITEM, "name": "meter", "assetId": "000-001", "quantity": 1,
                       "entityType": {"id": "type", "isLocation": False}, "parent": {"id": "box"},
                       "location": {"id": "shelf"}, "tags": [{"id": "tag"}], "notes": "private notes",
                       "fields": [{"name": "pin", "type": "text", "textValue": "private code"}],
                       "serialNumber": "private serial", "purchasePrice": 345.67, "insured": True,
                       "soldTo": "private buyer", "warrantyDetails": "private warranty", "archived": False,
                       "attachments": [{"id": "photo"}], "children": []}
        self.target = {"id": DEST, "name": "drawer", "entityType": {"isLocation": True}}
        self.children = []

    def respond(self, request, timeout):
        url = urlsplit(request.full_url)
        path = url.path[len("/api/v1"):]
        params = parse_qs(url.query)
        method = request.get_method()
        self.calls.append((method, path, json.loads(request.data) if request.data else None))
        if path == "/entities" and method == "GET":
            if "parentIds" in params:
                self.assertEqual(params["includeArchived"], ["true"])
                result = {"items": self.children}
            elif params.get("isLocation") == ["true"]:
                result = {"items": [{"id": DEST, "name": "drawer"}]}
            else:
                result = {"items": [{"id": ITEM, "name": "meter", "assetId": "000-001"}]}
        elif path == PATH:
            result = self.detail
        elif path == "/entities/" + DEST:
            result = self.target
        elif path == PATH + "/path":
            result = []
        elif path == "/entity-types":
            result = [{"id": "type", "isLocation": False}]
        elif path == "/entities" and method == "POST":
            result = {"id": ITEM}
        elif path == "/users/self/api-keys" and method == "GET":
            result = [{"id": ITEM, "name": "test", "token": KEY, "secret": KEY}]
        else:
            self.fail("unexpected request %s %s" % (method, path))
        return io.BytesIO(json.dumps(result).encode())

    def cli(self, *args, code=0):
        stdout, stderr = io.StringIO(), io.StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            actual = homebox.main(list(args))
        output = stdout.getvalue() + stderr.getvalue()
        self.assertNotIn(KEY, output)
        self.assertEqual(actual, code, output)
        return output

    def test_preview_matches_full_put_and_preserves_unrequested_values(self):
        for ref in ("meter", "#000-001", "000-001", ITEM):
            for command in (("update", ref, "--quantity", "2"), ("move", ref, "--to", "drawer")):
                with self.subTest(command=command):
                    self.calls.clear()
                    output = self.cli(*command, "--dry-run", "--json")
                    self.assertNotIn("private", output)
                    self.assertNotIn("345.67", output)
                    self.assertTrue(all(method == "GET" for method, _, _ in self.calls))
                    preview = json.loads(output)
                    self.calls.clear()
                    self.cli(*command)
                    self.assertEqual(self.calls.count(("GET", PATH, None)), 1)
                    [(method, path, body)] = [call for call in self.calls if call[0] != "GET"]
                    self.assertEqual((method, path), ("PUT", PATH))
                    self.assertEqual((preview["method"], preview["path"]), (method, path))
                    self.assertEqual(set(preview["payload"]), set(body))
                    for key, value in preview["payload"].items():
                        if value != "[redacted]":
                            self.assertEqual(value, body[key])
                    expected = {key: self.detail[key] for key in ("name", "assetId", "fields", "notes", "serialNumber",
                                "purchasePrice", "insured", "soldTo", "warrantyDetails", "archived")}
                    expected.update(entityTypeId="type", tagIds=["tag"])
                    if command[0] == "move":
                        self.assertEqual(preview["changed"], ["locationId", "parentId"])
                        self.assertEqual(preview["changes"]["parentId"], {"before": "box", "after": DEST})
                        self.assertEqual(preview["changes"]["locationId"], {"before": "shelf", "after": None})
                        expected.update(parentId=DEST, quantity=1)
                    else:
                        self.assertEqual(preview["changes"], {"quantity": {"before": 1, "after": 2}})
                        expected.update(parentId="box", locationId="shelf", quantity=2)
                    self.assertEqual(body, expected)

    def test_failure_or_stale_detail_blocks_put(self):
        for key, value, ref in (("id", DEST, ITEM), ("name", "renamed", "meter"),
                                ("assetId", "000-002", "000-001")):
            with patch.dict(self.detail, {key: value}):
                self.cli("update", ref, "--quantity", "2", code=4 if key == "assetId" else 1)
        for key in ("tags", "fields"):
            with patch.dict(self.detail):
                del self.detail[key]
                self.cli("move", "meter", "--to", DEST, code=1)
        with patch.dict(self.detail, {"tags": [{"name": "missing id"}]}):
            self.cli("update", "meter", "--quantity", "2", code=1)
        self.assertTrue(all(method == "GET" for method, _, _ in self.calls))

    def test_sensitive_changes_hide_both_values(self):
        output = self.cli("update", "meter", "--field", "pin=private value", "--notes", "private note", "--dry-run")
        self.assertNotIn("private", output)
        preview = json.loads(output)
        self.assertEqual(preview["changed"], ["fields", "notes"])
        for change in preview["changes"].values():
            self.assertEqual(change, {"before": "[redacted]", "after": "[redacted]"})

    def test_create_with_fields_fetches_before_follow_up(self):
        command = ("item", "add", "meter", "--field", "label=private value")
        preview = self.cli(*command, "--dry-run")
        self.assertNotIn("private", preview)
        self.assertEqual([step["method"] for step in json.loads(preview)["follow_up"]], ["GET", "PUT"])
        self.cli(*command)
        self.assertEqual([call[:2] for call in self.calls[-3:]], [("POST", "/entities"), ("GET", PATH), ("PUT", PATH)])
        fields = self.calls[-1][2]["fields"]
        self.assertEqual(fields[0], self.detail["fields"][0])
        self.assertEqual(fields[1]["textValue"], "private value")

    def test_other_previews_omit_private_values_and_upload_contents(self):
        upload = self.config.parent / "private.txt"
        upload.write_bytes(b"private")
        for command in (("attach", ITEM, str(upload)), ("tag", "add", "test", "--description", "private"),
                        ("maintenance", "add", ITEM, "--name", "test", "--completed", "2026-01-01",
                         "--description", "private")):
            with patch.object(Path, "read_bytes", side_effect=AssertionError("read attachment")):
                output = self.cli(*command, "--dry-run")
            self.assertNotIn("private", output)
            self.assertEqual(json.loads(output)["method"], "POST")
        self.assertTrue(all(method == "GET" for method, _, _ in self.calls))

    def test_cascades_need_explicit_permission(self):
        self.children = [{"id": DEST, "archived": True}]
        self.assertTrue(json.loads(self.cli("delete", "meter", "--dry-run"))["requires_cascade"])
        self.cli("delete", "meter", "--yes", code=2)
        self.cli("delete", "meter", "--cascade", code=2)
        self.assertTrue(all(method == "GET" for method, _, _ in self.calls))
        self.cli("delete", "meter", "--yes", "--cascade")
        self.assertEqual(self.calls[-1], ("DELETE", PATH, None))

    def test_key_and_tag_delete_guards(self):
        for group in ("keys", "tag"):
            self.cli(group, "delete", ITEM, code=2)
            self.cli(group, "delete", "../bad", "--yes", code=2)
            result = self.cli(group, "delete", ITEM, "--yes", "--dry-run")
            self.assertEqual(json.loads(result)["method"], "DELETE")
        self.http.assert_not_called()

    def test_key_creation_disabled_and_list_metadata_only(self):
        for options in ([], ["--json"], ["--dry-run"]):
            self.assertIn("Profile", self.cli("keys", "create", "test", *options, code=2))
        self.http.assert_not_called()
        self.cli("keys", "list")
        self.assertEqual(json.loads(self.cli("keys", "list", "--json")), [{"name": "test", "id": ITEM}])
        self.http.side_effect = HTTPError("https://homebox.invalid", 403, "Forbidden", {}, io.BytesIO(KEY.encode()))
        self.cli("keys", "list", code=3)
        self.http.side_effect = HTTPError("https://homebox.invalid", 401, "Unauthorized", {}, io.BytesIO(KEY.encode()))
        self.cli("whoami", code=3)

    def test_private_config_leaves_existing_directory_untouched(self):
        self.config.parent.chmod(0o750)
        command = ("config", "init", "--url", "https://homebox.invalid")
        self.cli(*command, "--dry-run")
        self.assertFalse(self.config.exists())
        self.cli(*command)
        self.cli(*command, code=1)
        self.cli(*command, "--force")
        self.assertEqual(json.loads(self.config.read_text())["api_key"], KEY)
        self.assertIn("(set)", self.cli("config", "show"))
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE(self.config.stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(self.config.parent.stat().st_mode), 0o750)
        self.http.assert_not_called()


if __name__ == "__main__":
    unittest.main()
