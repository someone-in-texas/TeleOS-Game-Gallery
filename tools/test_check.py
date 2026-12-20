"""In-memory fixtures only. Run with python3 -I -B tools/test_check.py."""

import hashlib
import importlib.util
import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

# Load the checker beside this test, even when validating a different checkout.
spec = importlib.util.spec_from_file_location("check", Path(__file__).with_name("check.py"))
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

REPO = "example/flight"
PIN = "1234567890" * 4
TREE = "a" * 40
SOURCE = f"""<repository>https://github.com/{REPO}</repository>
  <commit>{PIN}</commit><subdirectory>Games/Space Run</subdirectory>"""
IDENTITY = '<identity owner="100" repository="200"/>'
PREVIEW = '<preview src="art/stars.png" caption="Flying between two stars."/>'
SHOP = f"""<?xml version="1.0" encoding="UTF-8"?>
<shop format="1">
  <id>org.teleos.game-gallery</id><name>TeleOS Game Gallery</name><publisher>TeleOS</publisher>
  <version>1.0.0</version><description>Free games</description><updatePolicy>version</updatePolicy>
  <theme><background>assets/station.webp</background><logo>assets/teleos.png</logo>
    <music>assets/starlane.mp3</music><accentColor>#80AFFF</accentColor></theme>
  <collection name="Arcade"><cartridge id="test.stars">{SOURCE}</cartridge></collection>
  <collection name="Featured"><cartridge id="test.stars">{SOURCE}{IDENTITY}
    <label>Stars</label><note>Look up.</note>{PREVIEW}</cartridge></collection>
</shop>"""
GAME = b"""<cartridge schema="1" id="test.stars">
  <title>Stars</title><version>1.4.0</version><runtime type="web" root="site" network="https"/>
  <icon src="cover.webp"/><developerLog src="log.html"/>
</cartridge>"""
PAD_SHOP = SHOP.replace("cartridge", "controller").replace("test.stars", "test.pad")
PAD = b"""<controller schema="1" id="test.pad" name="Flight Pad" version="1.2" updatePolicy="commit"
                     driver="gamecontroller" layout="switch">
  <match vendor="Example Pad"/>
  <buttons south="east" east="south" rightStick="none" capture="rightStick"/>
  <axes leftY="-leftY"/>
  <shopListing><developer>Studio</developer><minimumAge>6</minimumAge>
    <icon src="cover.webp"/><requirement>Bluetooth</requirement></shopListing>
</controller>"""
HID = b"""<controller schema="1" id="test.pad" name="Test Pad" version="2.0.1" driver="hid" layout="standard">
  <device vendorID="0x1234" productID="0" product="Test Pad" transport="USB" usage="joystick"/>
  <report bytes="5" id="0x02">
    <button name="home" byte="1" bit="0"/>
    <hat byte="1" shift="4"/>
    <axis name="leftY" byte="2" format="s16be" min="-110" center="0" max="110" invert="true"/>
    <trigger name="rightTrigger" byte="4"/>
  </report>
</controller>"""


class Structure(unittest.TestCase):
    def test_default_is_offline_and_upstream_exit_statuses_are_distinct(self):
        with patch.object(check, "local", return_value=SHOP.encode()), patch.object(check, "check_theme"), \
                patch.object(check, "upstream") as upstream, redirect_stdout(io.StringIO()), \
                redirect_stderr(io.StringIO()):
            with patch.object(check.sys, "argv", ["check.py"]):
                self.assertEqual(check.main(), 0)
                upstream.assert_not_called()
            with patch.object(check.sys, "argv", ["check.py", "--upstream"]):
                upstream.side_effect = check.Invalid("wrong source")
                self.assertEqual(check.main(), 1)
                upstream.side_effect = check.Unavailable("rate limited")
                self.assertEqual(check.main(), 2)

    def reject(self, pairs):
        for before, after in pairs:
            with self.subTest(change=after):
                self.assertIn(before, SHOP)
                with self.assertRaises(check.Invalid):
                    check.catalog(SHOP.replace(before, after, 1).encode())

    def test_shared_game_and_future_versions(self):
        for version in ("1", "1.1", "2.0.0-rc.2+build.001", "10.12.32"):
            items = check.catalog(SHOP.replace("1.0.0", version).encode())
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0].identity, (100, 200))
            self.assertEqual(items[0].pictures[0][0], "art/stars.png")

    def test_invalid_versions(self):
        self.reject([("1.0.0", v) for v in
                     ("", "v1", "01", "1.02", "1.0.0.0", "1.0-01", "2+", "2-rc..3", "1" * 33)])

    def test_personal_controller_ids_and_conflicts(self):
        for value in ("test", "teleos.pad", "my..pad", "my.pad!", "my.Pad", "a." + "b" * 95):
            with self.subTest(value=value), self.assertRaises(check.Invalid):
                check.catalog(PAD_SHOP.replace("test.pad", value).encode())
        with self.assertRaises(check.Invalid):
            check.catalog(SHOP.replace("cartridge", "controller", 2).encode())
        for forbidden in ('<access type="account" url="https://example.org"/>', '<minimumTeleOSVersion>1</minimumTeleOSVersion>'):
            with self.assertRaises(check.Invalid):
                check.catalog(PAD_SHOP.replace(IDENTITY, IDENTITY + forbidden).encode())

    def test_reject_access_overrides_and_conflicts(self):
        self.reject([
            (IDENTITY, ""), ('owner="100"', 'owner="0"'), ('repository="200"', 'repository="01"'),
            (PIN, "0" * 40), (PIN, "main"), (PIN, "b" * 40), (PIN, "F" * 40),
            (REPO, "example/changed"), ("test.stars", "test.changed"), ("Space Run", "Other"),
            (SOURCE, SOURCE + '<note>Another note</note>'),
            (SOURCE, SOURCE + '<access type="purchase" url="https://example.org"/>'),
            (SOURCE, SOURCE + "<folder>local</folder>"), ("Featured", "arcade"),
            (PREVIEW, PREVIEW * 2), (PREVIEW, "".join(PREVIEW.replace("stars", str(i)) for i in range(9))),
            ("#80AFFF", "red"), ("1.0.0", "1</version><version>2"),
        ])

    def test_unsafe_paths_and_xml(self):
        self.reject([("art/stars.png", p) for p in
                     ("../a.png", "a/.git/b.png", "/a.png", "a%20b.png", "a.svg", "a//b.jpg",
                      "https://example.org/a.jpg", "a\\b.png", "a.png?src=1", "folder/ bad.png")])
        self.reject([
            ("https://github.com/", "https://github.com@localhost/"),
            ("https://github.com/", "http://github.com/"),
            ("Look up.", "Look&#x202e;up"), ("Look up.", "<![CDATA[notes]]>"),
            ("<shop ", '<!DOCTYPE shop><shop '), ("<shop ", '<shop xmlns="urn:example" '),
            ("<shop ", '<?inspect?><shop '), ("<shop ", '<shop extra="yes" '),
            ("Look up.", "<b>" * 17 + "</b>" * 17), ("Look up.", "<!--x-->" * 4096),
        ])


class Packages(unittest.TestCase):
    def verify(self, data, controller):
        item, = check.catalog((PAD_SHOP if controller else SHOP).encode())
        prefix = item.folder + "/"
        files = ("art/stars.png", prefix + "cover.webp", prefix + "site/index.html", prefix + "site/log.html")
        tree = {path: {"type": "blob", "size": 16, "mode": "100644"} for path in files}
        verify = check.check_controller if controller else check.check_game
        return verify(data, item, tree, prefix)

    def reject(self, data, pairs, controller=True):
        for before, after in pairs:
            with self.subTest(change=after):
                self.assertIn(before, data)
                with self.assertRaises(check.Invalid):
                    self.verify(data.replace(before, after, 1), controller)

    def test_both_minimum_declarations(self):
        for data, controller in [(GAME, False), (PAD, True)]:
            self.assertIsNone(self.verify(data, controller)[1])
            minimum = b"<minimumTeleOSVersion> \n2.1.0-rc.1+build.02\t</minimumTeleOSVersion>"
            first = data.index(b">") + 1
            with_minimum = data[:first] + minimum + data[first:]
            self.assertEqual(self.verify(with_minimum, controller)[1], "2.1.0-rc.1+build.02")
            self.reject(with_minimum, [
                (minimum, minimum * 2), (minimum, b"<extra>" + minimum + b"</extra>"),
                (b'schema="1"', b'schema="1" minimumTeleOSVersion="2"'),
                (b"minimumTeleOSVersion>", b'minimumTeleOSVersion min="1">'),
            ] + [(b"2.1.0-rc.1+build.02", v) for v in
                 (b"", b"v2", b"2.01", b"1-dev.01", b"1" * 33, b"<b>2</b>", b"2<!--note-->",
                  b"&#160;2", b"2.0&#x202E;")], controller)
            self.reject(data, [(b'schema="1"', b'schema="1" minimumTeleOSVersion="2"')], controller)

    def test_pinned_game_needs_numeric_version_with_any_policy(self):
        for policy in (b"", b"commit", b"version", b"release"):
            option = b"<updatePolicy>" + policy + b"</updatePolicy>" if policy else b""
            game = GAME.replace(b"<title>", option + b"<title>")
            self.assertEqual(self.verify(game, False)[0], "1.4.0")
            self.reject(game, [(b"<version>1.4.0</version>", b""), (b"1.4.0", b"beta"),
                               (b"1.4.0", b"1.04"), (b"1.4.0", b"1" * 33)], False)

    def test_personal_controller_rules(self):
        self.assertEqual(self.verify(PAD, True)[0], "1.2")
        self.reject(PAD, [
            (b"test.pad", b"test.other"), (b"Flight Pad", b"bad/name"), (b"Flight Pad", b".hidden"),
            (b'layout="switch"', b'layout="unknown"'), (b"1.2", b"legacy"), (b"1.2", b"2" * 25),
            (b' version="1.2"', b""), (b"gamecontroller", b"switch-pro"), (b"gamecontroller", b"horipad"),
            (b'<match vendor="Example Pad"/>', b""), (b"<match ", b'<match category="Stick" '),
            (b"<buttons ", b'<match vendor="Example Pad"/><buttons '),
            (b"<buttons ", b'<buttons home="none" '), (b' east="south"', b""),
            (b' rightStick="none"', b' rightStick="capture"'), (b"-leftY", b"leftX"),
            (b"<axes ", b"<output/><axes "), (b"cover.webp", b"missing.png"),
        ])
        with self.assertRaises(check.Invalid):
            self.verify(PAD.ljust(65537), True)

    def test_hid_mapped_inputs_and_ownership(self):
        self.assertEqual(self.verify(HID, True)[0], "2.0.1")
        self.reject(HID, [
            (b"0x1234", b"0"), (b"USB", b"wifi"), (b"joystick", b"keyboard"),
            (b'bytes="5"', b'bytes="513"'), (b'byte="1"', b'byte="0"'),
            (b'bit="0"', b'bit="4"'), (b'shift="4"', b'shift="5"'), (b"home", b"up"),
            (b"leftY", b"leftTrigger"), (b's16be', b's32be'), (b'center="0"', b'center="110"'),
            (b'byte="2"', b'byte="4"'), (b'byte="4"', b'byte="3"'), (b'true', b'yes'),
            (b'rightTrigger', b'rightStick'), (b'<trigger ', b'<trigger min="200" max="100" '),
            (b'<report ', b'<buttons/><report '),
        ])


class PinnedSource(unittest.TestCase):
    def setUp(self):
        self.items = check.catalog(SHOP.encode())
        self.base = "/repos/" + REPO
        self.info = {"full_name": REPO, "owner": {"id": 100}, "id": 200,
                     "private": False, "visibility": "public"}
        self.files = [{"type": "blob", "mode": "100644", "path": path, "size": 4}
                      for path in ("Games/Space Run/site/index.html", "Games/Space Run/site/log.html",
                                   "Games/Space Run/cover.webp", "art/stars.png")]
        self.files.append({"type": "blob", "mode": "100644", "path": "Games/Space Run/cartridge.xml",
                           "size": len(GAME), "sha": hashlib.sha1(f"blob {len(GAME)}\0".encode() + GAME).hexdigest()})
        self.calls = {
            self.base: self.info,
            self.base + "/git/commits/" + PIN: {"sha": PIN, "tree": {"sha": TREE}},
            self.base + "/git/trees/" + TREE + "?recursive=1": {"sha": TREE, "truncated": False, "tree": self.files},
            f"/{REPO}/{PIN}/Games/Space%20Run/cartridge.xml": GAME,
        }

    def verify(self):
        def get(path, limit, raw=False):
            response = self.calls.pop(path)
            self.assertEqual(raw, isinstance(response, bytes))
            self.assertLessEqual(limit, 8 * check.MIB)
            return response

        with redirect_stdout(io.StringIO()):
            check.upstream(self.items, get)
        self.assertFalse(self.calls)

    def test_nested_game_with_repository_root_preview(self):
        self.verify()

    def test_pinned_controller_uses_case_sensitive_manifest_and_no_game_entry(self):
        self.items = check.catalog(PAD_SHOP.encode())
        self.calls.pop(f"/{REPO}/{PIN}/Games/Space%20Run/cartridge.xml")
        self.calls[f"/{REPO}/{PIN}/Games/Space%20Run/Controller.xml"] = PAD
        del self.files[:2]
        self.files[-1].update(path="Games/Space Run/Controller.xml", size=len(PAD),
                              sha=hashlib.sha1(f"blob {len(PAD)}\0".encode() + PAD).hexdigest())
        self.verify()

    def test_recreated_repository(self):
        self.info["id"] = 201
        with self.assertRaises(check.Invalid):
            self.verify()

    def test_truncated_tree(self):
        self.calls[self.base + "/git/trees/" + TREE + "?recursive=1"]["truncated"] = True
        with self.assertRaises(check.Unavailable):
            self.verify()

    def test_large_manifest(self):
        self.files[-1]["size"] = 8 * check.MIB + 1
        with self.assertRaises(check.Invalid):
            self.verify()

    def test_linked_entry(self):
        self.files[0]["mode"] = "120000"
        with self.assertRaises(check.Invalid):
            self.verify()

    def test_absent_preview(self):
        self.files.pop(3)
        with self.assertRaises(check.Invalid):
            self.verify()

    def test_different_manifest(self):
        self.files[-1]["sha"] = "a" * 40
        with self.assertRaises(check.Invalid):
            self.verify()

    def test_http_failures_and_redirects(self):
        with patch.object(check.http.client, "HTTPSConnection") as connect:
            conn = connect.return_value
            for status, error in [(301, check.Invalid), (404, check.Invalid),
                                  (403, check.Unavailable), (429, check.Unavailable), (503, check.Unavailable)]:
                conn.getresponse.return_value.status = status
                with self.assertRaises(error):
                    check.request(self.base, 100)
            self.assertEqual(conn.request.call_count, 5)


if __name__ == "__main__":
    unittest.main()
