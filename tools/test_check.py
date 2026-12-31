"""Offline fixtures only. Run with python3 -I -B tools/test_check.py."""

import base64
import hashlib
import importlib.util
import io
import os
import tempfile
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
FRAME = '<screenshot src="art/stars.png" caption="Flying between two stars."/>'
SCREENS = f'<screenshots source="repository">{FRAME}</screenshots>'
COVER = '<cover src="assets/flight.webp" mode="fallback"/>'
GENRE = '<genre>Arcade</genre>'
CURATION = f'<label>Stars</label>{GENRE}<description>Look up.</description>{COVER}{SCREENS}'
SHOP = f"""<?xml version="1.0" encoding="UTF-8"?>
<shop format="1">
  <id>org.teleos.game-gallery</id><name>TeleOS Game Gallery</name><publisher>TeleOS</publisher>
  <version>1.1.0</version><description>Free games</description><updatePolicy>version</updatePolicy>
  <theme><background>assets/rings.webp</background><logo>assets/teleos.png</logo>
    <music>assets/starlane.mp3</music><accentColor>#80AFFF</accentColor></theme>
  <collection name="Arcade"><cartridge id="test.stars">{SOURCE}</cartridge></collection>
  <collection name="Featured"><cartridge id="test.stars">{SOURCE}{IDENTITY}
    {CURATION}</cartridge></collection>
</shop>"""
GAME = b"""<cartridge schema="1" id="test.stars">
  <title>Stars</title><version>1.4.0</version><runtime type="web" root="site" network="https"/>
  <icon src="cover.webp"/><developerLog src="log.html"/>
</cartridge>"""
PAD_SHOP = SHOP.replace(GENRE, "").replace("cartridge", "controller").replace("test.stars", "test.pad")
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
        with patch.object(check, "local", return_value=SHOP.encode()), patch.object(check, "check_media"), \
                patch.object(check, "check_moves", return_value={}), \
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
            items = check.catalog(SHOP.replace("1.1.0", version).encode())
            self.assertEqual(len(items), 1)
            self.assertEqual(items[0].identity, (100, 200))
            self.assertEqual(items[0].pictures[0][0], "art/stars.png")

    def test_curated_game_and_repeated_collections(self):
        item, = check.catalog(SHOP.replace(SOURCE, SOURCE + CURATION, 1).encode())
        self.assertEqual((item.label, item.genre, item.description), ("Stars", "Arcade", "Look up."))
        self.assertEqual(item.cover, check.Cover("assets/flight.webp", "fallback"))
        self.assertEqual(item.picture_source, "repository")
        self.assertEqual(item.pictures, [("art/stars.png", "Flying between two stars.")])
        mapping, = check.catalog(PAD_SHOP.encode())
        self.assertIsNone(mapping.genre)
        frames = "".join(FRAME.replace("stars.png", f"frame{i}.png") for i in reversed(range(8)))
        boundary = SHOP.replace(FRAME, frames).replace("Arcade</genre>", "G" * 40 + "</genre>")
        boundary = boundary.replace("Look up.", "D" * 480).replace("fallback", "override")
        item, = check.catalog(boundary.encode())
        self.assertEqual(item.cover.mode, "override")
        self.assertEqual([p for p, _ in item.pictures], [f"art/frame{i}.png" for i in reversed(range(8))])

    def test_conflicting_curated_fields(self):
        self.reject([(SOURCE, SOURCE + field) for field in (
            "<label>Another</label>", "<genre>Puzzle</genre>", "<description>Look down.</description>",
            COVER.replace("fallback", "override"), COVER.replace("flight", "another"),
            SCREENS.replace("Flying", "Diving"), SCREENS.replace("stars", "planets"),
        )])
        ordered = SCREENS.replace(FRAME, FRAME + FRAME.replace("stars.png", "sky.png"))
        reverse = SCREENS.replace(FRAME, FRAME.replace("stars.png", "sky.png") + FRAME)
        with self.assertRaises(check.Invalid):
            check.catalog(SHOP.replace(SCREENS, ordered).replace(SOURCE, SOURCE + reverse, 1).encode())
        with self.assertRaises(check.Invalid):
            check.catalog(SHOP.replace(SOURCE, SOURCE + SCREENS.replace("repository", "shop"), 1)
                          .replace("art/", "assets/").encode())

    def test_required_and_bounded_curated_fields(self):
        fields = ["<label>Stars</label>", GENRE, "<description>Look up.</description>", COVER, SCREENS]
        self.reject([(field, replacement) for field in fields for replacement in ("", field * 2)])
        self.reject([
            (GENRE, "<genre>" + "G" * 41 + "</genre>"), (GENRE, "<genre>  </genre>"),
            ("Look up.", "D" * 481), ("Look up.", "Two&#10;lines"), ("Look up.", "<p>Hi</p>"),
            (SCREENS, '<preview src="art/stars.png" caption="Legacy"/>'),
            (SCREENS, SCREENS.replace("repository", "web")), (FRAME, ""),
            (FRAME, FRAME.replace('caption="Flying between two stars."', "")),
            (FRAME, FRAME.replace("Flying between two stars.", "A" * 161)),
            (FRAME, FRAME.replace("Flying between two stars.", " ")),
            (FRAME, FRAME + FRAME.replace("stars.png", "STARS.PNG")),
            (FRAME, FRAME.replace("stars", "é") + FRAME.replace("stars", "e&#x301;")),
            (FRAME, FRAME.replace("<screenshot", '<screenshot source="shop"')),
            (COVER, COVER.replace(' mode="fallback"', "")), ("fallback", "replace"),
            (COVER, COVER.replace("<cover", '<cover source="repository"')),
            ("assets/rings.webp", "assets/station.webp"),
        ])
        with self.assertRaises(check.Invalid):
            check.catalog(SHOP.encode().ljust(256 * 1024 + 1))

    def test_shop_artwork_stays_under_assets(self):
        for source in ("", ' source="shop"'):
            local = SHOP.replace(' source="repository"', source).replace("art/stars.png", "assets/sky.jpg")
            item, = check.catalog(local.encode())
            self.assertEqual(item.picture_source, "shop")
            for path in ("art/sky.jpg", "/assets/sky.jpg", "assets/../sky.jpg", "https://example.org/sky.jpg",
                         "assets/.git/sky.jpg", "assets/sky.svg", "Assets/sky.jpg", "assets/sky%2F.png"):
                for field in ("assets/flight.webp", "assets/sky.jpg"):
                    with self.subTest(field=field, path=path), self.assertRaises(check.Invalid):
                        check.catalog(local.replace(field, path).encode())

    def test_invalid_versions(self):
        self.reject([("1.1.0", v) for v in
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
            (FRAME, FRAME * 2), (FRAME, "".join(FRAME.replace("stars", str(i)) for i in range(9))),
            ("#80AFFF", "red"), ("1.1.0", "1</version><version>2"),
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


class SourceMoves(unittest.TestCase):
    xml = """<sourceMoves format="1" shop="org.teleos.game-gallery">
      <move id="test.stars" kind="cartridge">
        <from url="https://github.com/example/original" owner="100" repository="199"/>
        <to url="https://github.com/example/flight" owner="100" repository="200"
            subdirectory="Games/Space Run"/>
        <reason>The game has a new home.</reason>
      </move>
    </sourceMoves>"""

    def test_repeat_placements_have_one_destination(self):
        entries = check.catalog(SHOP.encode())
        self.assertEqual(len(entries), 1)
        paths = check.check_moves(self.xml.encode(), entries)
        self.assertEqual(list(paths), ["test.stars"])
        self.assertEqual(paths["test.stars"][1][-1], "Games/Space Run")
        self.assertIsNone(paths["test.stars"][0][-1])

    def test_publisher_text_and_interelement_whitespace(self):
        entries = check.catalog(SHOP.encode())
        label = self.xml.replace("new home", "new home named xmlns=Stars")
        self.assertEqual(check.check_moves(label.encode(), entries), check.check_moves(self.xml.encode(), entries))
        for token in ("\u00a0", "\u0085", "\u200b", "\ufeff", "&#65279;", "&#x2028;"):
            with self.subTest(token=token), self.assertRaises(check.Invalid):
                check.check_moves(self.xml.replace("<to ", token + "<to ").encode(), entries)

    def test_reject_wrong_final_destination_or_unknown_authority(self):
        entries = check.catalog(SHOP.encode())
        for bad in (self.xml.replace("flight", "other"), self.xml.replace("200", "201"),
                    self.xml.replace("100", "101"), self.xml.replace("Games/", "games/"),
                    self.xml.replace("cartridge", "controller"), self.xml.replace("Space Run", ".."),
                    self.xml.replace("game-gallery", "another"), self.xml.replace("new home", "<html/>"),
                    self.xml.replace("original", "flight"), self.xml.replace("<move ", '<move trust="yes" '),
                    b"x" * 65537, b""):
            with self.subTest(data=str(bad)[:90]), self.assertRaises(check.Invalid):
                check.check_moves(bad.encode() if isinstance(bad, str) else bad, entries)


class GalleryMedia(unittest.TestCase):
    PNG = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAAAAAA6fptVAAAACklEQVR4nGNgAAAAAgABSK+kcQAAAABJRU5ErkJggg==")
    WEBP = base64.b64decode("UklGRhwAAABXRUJQVlA4TA8AAAAvAAAAAAfQ/4j+ByKi/wEA")
    # A single-component header and scan. Pixel decoding belongs to TeleOS.
    JPEG = bytes.fromhex("ffd8 ffc0 000b 08 0001 0002 01 01 11 00 ffda 0008 01 0100 003f00 0f ffd9")
    AUDIO = b"\xff\xfb\x90\0" + bytes(413)

    def test_still_headers_match_extensions_and_dimensions(self):
        def pixels(suffix, data):
            return check.image_pixels("assets/test." + suffix, data)

        self.assertEqual(pixels("webp", self.WEBP), 1)
        self.assertEqual(pixels("png", self.PNG), 1)
        self.assertEqual(pixels("jpg", self.JPEG), 2)
        self.assertEqual(pixels("jpeg", self.JPEG), 2)
        for suffix, data in (("png", self.PNG), ("jpg", self.JPEG), ("webp", self.WEBP)):
            for length in range(len(data)):
                with self.subTest(suffix=suffix, length=length), self.assertRaises(check.Invalid):
                    pixels(suffix, data[:length])
        for suffix, data in (
            ("png", self.WEBP), ("webp", self.JPEG), ("jpg", self.PNG),
            ("png", self.PNG.replace(b"IDAT", b"acTL")),
            ("webp", self.WEBP.replace(b"VP8L", b"ANIM")),
            ("webp", self.WEBP[:21] + (4096).to_bytes(4, "little") + self.WEBP[25:]),
            ("webp", self.WEBP[:21] + ((3000 << 14) + 3000).to_bytes(4, "little") + self.WEBP[25:]),
            ("jpg", self.JPEG.replace(b"\x00\x02", b"\x00\x00")),
        ):
            with self.subTest(suffix=suffix, data=data), self.assertRaises(check.Invalid):
                pixels(suffix, data)

    def test_local_media_checked_once_no_repository_files(self):
        files = {"assets/teleos.png": self.PNG, "assets/rings.webp": self.WEBP,
                 "assets/starlane.mp3": self.AUDIO, "assets/flight.webp": self.WEBP,
                 "assets/menu.jpg": self.JPEG}
        frames = FRAME.replace("art/stars.png", "assets/flight.webp") + FRAME.replace("art/stars.png", "assets/menu.jpg")
        local = SHOP.replace(' source="repository"', "").replace(FRAME, frames)
        for shop in (SHOP, local):
            with patch.object(check, "local", side_effect=lambda name, limit: files[name]) as read:
                check.check_media(check.catalog(shop.encode()))
            expected = set(files) if shop == local else set(files) - {"assets/menu.jpg"}
            self.assertCountEqual([name for (name, _), _ in read.call_args_list], expected)
            for (path, limit), _ in read.call_args_list:
                self.assertEqual(limit, (12 if path.endswith(".mp3") else 4) * check.MIB)
        for path in files:
            with self.subTest(path=path), self.assertRaisesRegex(check.Invalid, "MP3|assets/"), \
                    patch.object(check, "local", side_effect=lambda name, limit: b"bad" if name == path else files[name]):
                check.check_media(check.catalog(local.encode()))

    def test_mp3_packet_bounds_and_duration(self):
        id3 = b"ID3\x04" + bytes(6)
        check.check_music(id3 + self.AUDIO * 3)
        maximum_frames = 180 * 44100 // 1152
        check.check_music(self.AUDIO * maximum_frames)
        for data in (self.AUDIO[:-1], self.AUDIO[:4], id3, b"ID3" + b"\xff" * 7,
                     self.AUDIO * (maximum_frames + 1)):
            with self.subTest(length=len(data)), self.assertRaises(check.Invalid):
                check.check_music(data)

    def test_total_bytes_and_pixels_include_theme_and_local_art(self):
        frames = "".join(FRAME.replace("art/stars.png", f"assets/{i}.png") for i in range(8))
        items = check.catalog(SHOP.replace(' source="repository"', "").replace(FRAME, frames).encode())
        with patch.object(check, "local", return_value=self.AUDIO), \
                patch.object(check, "image_pixels", return_value=8_294_400), \
                self.assertRaisesRegex(check.Invalid, "80 million"):
            check.check_media(items)

        image = bytes(4 * check.MIB)

        def read(path, limit):
            if path.endswith(".mp3"):
                return self.AUDIO
            check.require(len(image) <= limit, "Gallery byte limit")
            return image

        with patch.object(check, "local", side_effect=read), patch.object(check, "image_pixels", return_value=1), \
                self.assertRaisesRegex(check.Invalid, "byte limit"):
            check.check_media(items)

    def test_exact_regular_file_only(self):
        original = Path.cwd()
        with tempfile.TemporaryDirectory() as folder:
            try:
                os.chdir(folder)
                Path("assets").mkdir()
                image = Path("assets/file.png")
                image.write_bytes(self.PNG)
                self.assertEqual(check.local(str(image), len(self.PNG)), self.PNG)
                Path("link").symlink_to("assets")
                Path("assets/link.png").symlink_to("file.png")
                Path("assets/empty.png").touch()
                os.mkfifo("assets/pipe.png")
                for path in ("../file.png", "assets/.hidden.png", "Assets/file.png", "assets/File.png",
                             "assets", "link/file.png", "assets/link.png", "assets/empty.png", "assets/pipe.png"):
                    with self.subTest(path=path), self.assertRaises(check.Invalid):
                        check.local(path, 1024)
                with self.assertRaises(check.Invalid):
                    check.local(str(image), len(self.PNG) - 1)
                os.link(image, "assets/second.png")
                with self.assertRaises(check.Invalid):
                    check.local(str(image), 1024)
            finally:
                os.chdir(original)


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

    def test_nested_game_with_repository_root_screenshot(self):
        self.verify()

    def test_shop_artwork_is_never_looked_up_in_the_game_repository(self):
        self.items = check.catalog(SHOP.replace(' source="repository"', "")
                                   .replace("art/stars.png", "assets/local.webp").encode())
        self.files.pop(3)
        self.verify()

    def test_bad_repository_screenshot(self):
        for change in ({"mode": "120000"}, {"size": 4 * check.MIB + 1}, {"size": 0}):
            with self.subTest(change=change), self.assertRaises(check.Invalid):
                self.setUp()
                self.files[3].update(change)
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

    def test_absent_repository_screenshot(self):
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
