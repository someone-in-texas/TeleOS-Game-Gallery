"""Check the Gallery in the working directory. Python 3.9+, standard library only.

The default check stays offline. --upstream also reads anonymous GitHub metadata
and the pinned package manifests into memory. No cloning, separate artwork downloads,
HTML loading or package execution. Human review still covers price, licensing
and gameplay. TeleOS performs the full media and package validation.
"""

import argparse
import binascii
import hashlib
import http.client
import importlib.util
import json
import os
import re
import stat
import sys
import unicodedata
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from urllib.parse import quote

# Use the verifier beside this script, including when a trusted base checkout
# validates an untrusted catalog in another working directory.
_reader = importlib.util.spec_from_file_location("source_moves", Path(__file__).with_name("source_moves.py"))
source_moves = importlib.util.module_from_spec(_reader)
_reader.loader.exec_module(source_moves)

MIB = 1024 * 1024
MANIFEST = "TeleOS-Shop.xml"
PACKAGES = {"cartridge": ("cartridge.xml", 8 * MIB), "controller": ("Controller.xml", 65536)}
MINIMUM = "minimumTeleOSVersion"
POLICIES = (None, "commit", "release", "version")
GALLERY = {"id": "org.teleos.game-gallery", "name": "TeleOS Game Gallery",
           "publisher": "TeleOS", "updatePolicy": "version"}
THEME = {"background": "assets/rings.webp", "logo": "assets/teleos.png",
         "music": "assets/starlane.mp3"}
COLORS = {"accentColor", "textColor"}
PIN = re.compile(r"[a-f0-9]{40}")
DECLARATION = re.compile(
    r"""^<\?xml\s+version\s*=\s*['"]1\.0['"](?:\s+encoding\s*=\s*['"](?i:utf-8)['"])?"""
    r"""(?:\s+standalone\s*=\s*['"](?:yes|no)['"])?\s*\?>"""
)


class Invalid(Exception):
    """An invalid catalog or confirmed mismatch with a reviewed source."""


class Unavailable(Exception):
    """The public check could not establish the result."""


def require(ok, message):
    if not ok:
        raise Invalid(message)


class LimitedTree(ET.TreeBuilder):
    def __init__(self):
        super().__init__()
        self.nodes = 0
        self.stack = []

    def start_ns(self, prefix, uri):
        raise Invalid("XML namespaces are unsupported")

    def count(self):
        self.nodes += 1
        require(self.nodes <= 4096, "XML exceeds 4,096 elements and comments")

    def comment(self, text):
        self.count()
        require(not self.stack or self.stack[-1] != MINIMUM, f"Use plain text in <{MINIMUM}>")

    def start(self, tag, attrs):
        self.count()
        self.stack.append(tag)
        require(len(self.stack) <= 16 and len(attrs) <= 32, "XML too deep or too many attributes")
        require(all(len(k.encode()) <= 64 and ":" not in k for k in (tag, *attrs)),
                "Invalid XML name")
        return super().start(tag, attrs)

    def end(self, tag):
        self.stack.pop()
        return super().end(tag)


def xml(data):
    try:
        text = data.decode("utf-8-sig")
        head = DECLARATION.match(text[:256])
        body = text[head.end():] if head else text
        require("\0" not in body and "<?" not in body and not re.search(r"<!(?!--)", body),
                "Use plain XML 1.0 without DTDs, CDATA or processing instructions")
        return ET.fromstring(text, parser=ET.XMLParser(target=LimitedTree()))
    except (ET.ParseError, UnicodeError) as exc:
        raise Invalid(f"Invalid UTF-8 XML ({exc})") from exc


def structure(node, attrs=(), children=(), optional=()):
    require(set(attrs) <= set(node.attrib) <= set(attrs) | set(optional),
            f"Check attributes on <{node.tag}>")
    require(not (node.text or "").strip() and all(not (n.tail or "").strip() for n in node),
            f"Unexpected text inside <{node.tag}>")
    for n in node:
        require(n.tag in children, f"Unexpected <{n.tag}> inside <{node.tag}>")


def one(node, name, required=False):
    matches = node.findall(name)
    require(len(matches) <= 1, f"Duplicate <{name}>")
    require(matches or not required, f"Missing <{name}>")
    return matches[0] if matches else None


def plain(value, limit, field):
    require(value.strip() and len(value) <= limit and
            all(unicodedata.category(c) not in {"Cc", "Cf", "Zl", "Zp"} for c in value),
            f"Use one line of plain text up to {limit} characters for {field}")
    return value


def field(node, name, limit, required=True, trim=True):
    n = one(node, name, required)
    if n is None:
        return None
    require(not len(n) and not n.attrib, f"Expected plain text in <{name}>")
    value = n.text or ""
    return plain(value.strip() if trim else value, limit, name)


def version(value):
    require(1 <= len(value) <= 32, "Expected a version up to 32 ASCII characters")
    core, _, build = value.partition("+")
    numbers, _, pre = core.partition("-")
    require(re.fullmatch(r"(0|[1-9][0-9]*)(\.(0|[1-9][0-9]*)){0,2}", numbers),
            "Expected a numeric version without leading zeroes")
    for separator, suffix, base in [("-", pre, core), ("+", build, value)]:
        if separator in base:
            for part in suffix.split("."):
                require(re.fullmatch(r"[0-9a-zA-Z-]+", part) and
                        not (separator == "-" and re.fullmatch(r"0[0-9]+", part)),
                        "Invalid version suffix")


def minimum_version(root):
    # A minimum anywhere else could be silently ignored by another reader.
    require(all(MINIMUM not in n.attrib for n in root.iter()), f"Use <{MINIMUM}> as a child, not an attribute")
    declarations = list(root.iter(MINIMUM))
    if declarations:
        node = declarations[0]
        require(len(declarations) == 1 and node in root and not node.attrib and not len(node),
                f"Use one plain <{MINIMUM}> directly inside <{root.tag}>")
        value = (node.text or "").strip(" \t\r\n")
        version(value)
        return value


def slug(url):
    match = re.fullmatch(r"https://github\.com/([a-zA-Z0-9-]{1,39})/([a-zA-Z0-9_.-]{1,100})", url)
    require(match, "Use a canonical HTTPS GitHub owner/repository URL")
    owner, name = match.groups()
    require(owner.strip("-") == owner and "--" not in owner and name.strip(".") == name
            and not name.lower().endswith(".git"), "Invalid GitHub owner or repository name")
    return owner + "/" + name


def relative(path, image=False):
    parts = path.split("/")
    require(len(parts) <= 64 and len(path.encode()) <= 1024 and
            not any(c in path for c in "\\:%?#") and
            all(p and p.strip() == p and p[0] not in ".~" and len(p.encode()) <= 255 for p in parts),
            "Expected an ordinary relative path inside the repository")
    plain(path, 1024, "path")
    if image:
        require(path.lower().endswith((".png", ".jpg", ".jpeg", ".webp")), "Expected a still image path")
    return path


def screenshots(node):
    images = []
    for pic in node.findall("screenshot"):
        structure(pic, ("src", "caption"))
        images.append((relative(pic.get("src"), image=True), plain(pic.get("caption"), 160, "caption")))
    keys = {unicodedata.normalize("NFC", path).lower() for path, _ in images}
    require(len(keys) == len(images) <= 8, "Use at most eight distinct screenshot paths")
    return images


def gallery_image(path):
    relative(path, image=True)
    require(path.startswith("assets/"), "Keep local Gallery artwork inside assets/")
    return path


@dataclass(frozen=True)
class Cover:
    src: str
    mode: str


@dataclass
class Listing:
    kind: str
    package_id: str
    repo: str
    commit: str
    folder: str
    identity: tuple
    label: Optional[str]
    genre: Optional[str]
    description: Optional[str]
    cover: Optional[Cover]
    picture_source: Optional[str]
    pictures: list

    def merge(self, other):
        require(self.kind == other.kind and self.package_id == other.package_id and self.commit == other.commit,
                f"Conflicting kind, ID or commit for {self.repo}")
        for name in ("identity", "label", "genre", "description", "cover", "picture_source", "pictures"):
            old, new = getattr(self, name), getattr(other, name)
            require(not old or not new or old == new, f"Conflicting {name} for {self.package_id}")
            setattr(self, name, old or new)


def controller_id(value):
    require(len(value) <= 96 and not value.startswith("teleos.") and
            re.fullmatch(r"[a-z][a-z0-9-]*(\.[a-z][a-z0-9-]*)+", value), "Invalid personal controller ID")


def listing(node):
    structure(node, ("id",), {"repository", "commit", "identity", "subdirectory",
                              "label", "genre", "description", "cover", "screenshots"})
    package_id = node.get("id")
    if node.tag == "controller":
        controller_id(package_id)
    else:
        require(len(package_id) <= 120 and all(re.fullmatch(r"[a-z][a-z0-9-]{0,62}", part)
                and not part.endswith("-") for part in package_id.split(".")), "Invalid cartridge ID")
    repo = slug(field(node, "repository", 240))
    pin = field(node, "commit", 40)
    require(PIN.fullmatch(pin) and pin != "0" * 40, f"Pin {package_id} to a full lowercase commit")
    folder = field(node, "subdirectory", 1024, required=False, trim=False)
    identity = one(node, "identity")
    ids = ()
    if identity is not None:
        structure(identity, ("owner", "repository"))
        raw = [identity.get(k) for k in ("owner", "repository")]
        require(all(re.fullmatch(r"[1-9][0-9]{0,18}", n) and int(n) < 2**63 for n in raw),
                f"Invalid numeric GitHub identity for {package_id}")
        ids = tuple(map(int, raw))
    cover = None
    image = one(node, "cover")
    if image is not None:
        structure(image, ("src", "mode"))
        require(image.get("mode") in ("fallback", "override"), "Choose fallback or override for the cover")
        cover = Cover(gallery_image(image.get("src")), image.get("mode"))
    source, pictures = None, []
    group = one(node, "screenshots")
    if group is not None:
        structure(group, children=("screenshot",), optional=("source",))
        source = group.get("source", "shop")
        require(source in ("shop", "repository"), "Choose shop or repository for the screenshots")
        pictures = screenshots(group)
        require(pictures, "Supply one to eight captioned screenshots")
        if source == "shop":
            for path, _ in pictures:
                gallery_image(path)
    return Listing(node.tag, package_id, repo, pin, relative(folder) if folder else "", ids,
                   field(node, "label", 80, False), field(node, "genre", 40, False),
                   field(node, "description", 480, False), cover, source, pictures)


def catalog(data):
    require(0 < len(data) <= 256 * 1024, "Expected TeleOS-Shop.xml up to 256 KiB")
    shop = xml(data)
    require(shop.tag == "shop" and shop.get("format") == "1", "Expected shop format 1")
    structure(shop, ("format",), {*GALLERY, "version", "description", "theme", "collection"})
    for name, expected in GALLERY.items():
        require(field(shop, name, 120) == expected, f"Unexpected Gallery {name}")
    version(field(shop, "version", 32))
    field(shop, "description", 480)
    theme = one(shop, "theme", True)
    structure(theme, children={*THEME, *COLORS})
    for name, expected in THEME.items():
        require(field(theme, name, 1024, trim=False) == expected, f"Expected {expected}")
    for color in COLORS:
        value = field(theme, color, 7, False)
        require(value is None or re.fullmatch("#[0-9a-fA-F]{6}", value), f"Expected #RRGGBB in {color}")

    groups = shop.findall("collection")
    require(1 <= len(groups) <= 32, "Expected 1–32 collections")
    names, entries, references = set(), {}, 0
    for group in groups:
        structure(group, ("name",), PACKAGES)
        name = plain(group.get("name"), 80, "collection").strip().lower()
        require(name not in names and len(group), "Empty or duplicate collection")
        names.add(name)
        for node in group:
            references += 1
            item = listing(node)
            key = (item.repo.lower(), item.folder)
            if key in entries:
                entries[key].merge(item)
            else:
                entries[key] = item
    require(references <= 512 and len(entries) <= 128, "Too many listings")
    ids, repositories, numbers, owners = set(), {}, {}, {}
    for item in entries.values():
        require(item.package_id not in ids, f"Different sources claim {item.package_id}")
        ids.add(item.package_id)
        require(item.identity, f"Missing GitHub identity for {item.package_id}")
        require(item.label and item.description and item.cover and item.pictures,
                f"Supply a label, description, cover and screenshots for {item.package_id}")
        require(item.kind == "controller" or item.genre, f"Supply a genre for {item.package_id}")
        owner, number = item.identity
        repo = item.repo.lower()
        require(repositories.setdefault(repo, item.identity) == item.identity
                and numbers.setdefault(number, repo) == repo
                and owners.setdefault(repo.split('/')[0], owner) == owner,
                f"Conflicting GitHub identity for {repo}")
    return list(entries.values())


def local(name, limit):
    # Catalog artwork is contributor-supplied. Open every component relative
    # to its checked directory, never following a link or waiting on a FIFO.
    parts = relative(name).split("/")
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    fd = os.open(".", flags | os.O_DIRECTORY)
    try:
        for i, part in enumerate(parts):
            with os.scandir(fd) as files:
                require(any(entry.name == part for entry in files), f"Missing {name} or wrong case")
            child = os.open(part, flags | (os.O_DIRECTORY if i + 1 < len(parts) else 0), dir_fd=fd)
            os.close(fd)
            fd = child
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and 0 < info.st_size <= limit,
                f"Expected a nonempty regular file up to {limit} bytes for {name}")
        with os.fdopen(fd, "rb", closefd=False) as stream:
            data = stream.read(info.st_size + 1)
        require(len(data) == info.st_size and os.fstat(fd).st_ctime_ns == info.st_ctime_ns,
                f"{name} changed during validation")
        return data
    except OSError as exc:
        raise Invalid(f"Cannot open a regular file without links at {name}") from exc
    finally:
        os.close(fd)


def png_size(data):
    require(data.startswith(b"\x89PNG\r\n\x1a\n\0\0\0\rIHDR"), "Expected a PNG header")
    pos, pixels = 8, False
    while pos + 12 <= len(data):
        length = int.from_bytes(data[pos:pos + 4], "big")
        kind = data[pos + 4:pos + 8]
        end = pos + 8 + length
        require(end + 4 <= len(data) and
                binascii.crc32(data[pos + 4:end]) == int.from_bytes(data[end:end + 4], "big"),
                "Incomplete or damaged PNG chunk")
        require(kind not in (b"acTL", b"fcTL", b"fdAT") and (kind != b"IHDR" or pos == 8),
                "Expected a still PNG")
        if kind == b"IEND":
            require(pixels and not length and end + 4 == len(data), "Invalid PNG ending")
            return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")
        pixels |= kind == b"IDAT" and length > 0
        pos = end + 4
    raise Invalid("Missing PNG ending")


def webp_size(data):
    require(data[:4] == b"RIFF" and data[8:12] == b"WEBP"
            and int.from_bytes(data[4:8], "little") == len(data) - 8, "Incomplete WebP")
    pos, canvas, frame = 12, None, None
    while pos + 8 <= len(data):
        kind = data[pos:pos + 4]
        size = int.from_bytes(data[pos + 4:pos + 8], "little")
        header = data[pos + 8:pos + 18]
        require(pos + 8 + size <= len(data) and kind not in (b"ANIM", b"ANMF"), "Expected a still WebP")
        if kind == b"VP8X":
            require(pos == 12 and size == 10 and not header[0] & 2, "Invalid or animated WebP canvas")
            canvas = tuple(1 + int.from_bytes(header[i:i + 3], "little") for i in (4, 7))
        elif kind == b"VP8L":
            require(not frame and size > 5 and header[0] == 47 and header[4] < 32, "Invalid lossless WebP")
            bits = int.from_bytes(header[1:5], "little")
            frame = (bits & 16383) + 1, ((bits >> 14) & 16383) + 1
        elif kind == b"VP8 ":
            require(not frame and size > 10 and not header[0] & 1 and header[3:6] == b"\x9d\x01\x2a",
                    "Invalid WebP keyframe")
            frame = tuple(int.from_bytes(header[i:i + 2], "little") & 16383 for i in (6, 8))
        pos += 8 + size + (size & 1)
    require(pos == len(data) and frame and (not canvas or frame == canvas), "Invalid WebP frame or size")
    return frame


def jpeg_size(data):
    require(data.startswith(b"\xff\xd8") and data.endswith(b"\xff\xd9"), "Incomplete JPEG")
    pos, frame = 2, None
    while pos + 4 <= len(data):
        require(data[pos] == 255, "Invalid JPEG marker")
        if data[pos + 1] == 255:
            pos += 1
            continue
        marker = data[pos + 1]
        size = int.from_bytes(data[pos + 2:pos + 4], "big")
        end = pos + 2 + size
        require(size >= 2 and end <= len(data) - 2, "Incomplete JPEG segment")
        if marker in (0xc0, 0xc1, 0xc2):
            require(not frame and size >= 11 and size == 8 + 3 * data[pos + 9], "Invalid JPEG frame")
            frame = tuple(int.from_bytes(data[pos + i:pos + i + 2], "big") for i in (7, 5))
        elif marker == 0xda:
            require(frame and size >= 8 and size == 6 + 2 * data[pos + 4] and end < len(data) - 2
                    and data.find(b"\xff\xd9", end) == len(data) - 2, "Invalid JPEG scan")
            return frame
        pos = end
    raise Invalid("Missing JPEG scan")


def image_pixels(path, data):
    # Structural checks only. TeleOS decodes the actual image and audio packets.
    suffix = gallery_image(path).rsplit(".", 1)[1].lower()
    read_size = {"png": png_size, "webp": webp_size, "jpg": jpeg_size, "jpeg": jpeg_size}
    try:
        width, height = read_size[suffix](data)
        require(0 < width <= 4096 and 0 < height <= 4096 and width * height <= 8294400,
                "Invalid image dimensions")
    except Invalid as exc:
        raise Invalid(f"{path} — {exc}") from exc
    return width * height


def check_music(data):
    # Walk MPEG Layer III packet lengths without decoding samples. Account for
    # variable bit rates so that a small file cannot exceed the duration limit.
    pos, end = 0, len(data)
    if data.startswith(b"ID3"):
        require(end >= 10 and max(data[6:10]) < 128, "Invalid MP3 ID3 header")
        pos = 10 + sum(v << shift for v, shift in zip(data[6:10], (21, 14, 7, 0)))
        if data[3] == 4 and data[5] & 16:
            pos += 10  # ID3v2.4 footer
    if data[-128:-125] == b"TAG":
        end -= 128
    rates = (44100, 48000, 32000)
    mpeg1 = (0, 32, 40, 48, 56, 64, 80, 96, 112, 128, 160, 192, 224, 256, 320)
    mpeg2 = (0, 8, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 128, 144, 160)
    samples, rate = 0, None
    while pos + 4 <= end:
        sync, flags, encoding = data[pos:pos + 3]
        version = (flags >> 3) & 3
        bitrate, frequency = encoding >> 4, (encoding >> 2) & 3
        require(sync == 255 and flags & 0xe6 == 0xe2 and version != 1 and
                0 < bitrate < 15 and frequency < 3, "Invalid MP3 packet")
        current = rates[frequency] // {3: 1, 2: 2, 0: 4}[version]
        require(rate is None or rate == current, "Inconsistent MP3 sample rate")
        rate = current
        count, kbps = (1152, mpeg1[bitrate]) if version == 3 else (576, mpeg2[bitrate])
        samples += count
        pos += count * 125 * kbps // rate + ((encoding >> 1) & 1)
    require(pos == end and samples and samples <= 180 * rate, "Expected complete MP3 audio up to 180 seconds")


def check_media(entries):
    music = local(THEME["music"], 12 * MIB)
    check_music(music)
    paths = [THEME["logo"], THEME["background"]]
    for item in entries:
        paths.append(item.cover.src)
        if item.picture_source == "shop":
            paths.extend(path for path, _ in item.pictures)
    remaining, pixels = 32 * MIB - len(music), 0
    for path in dict.fromkeys(paths):
        data = local(path, min(4 * MIB, remaining))
        remaining -= len(data)
        pixels += image_pixels(path, data)
        require(pixels <= 80_000_000, "Gallery images exceed 80 million pixels")


def request(path, limit, raw=False):
    # The host never comes from XML or a response. HTTPSConnection does not
    # follow redirects, consult .netrc or forward checkout credentials.
    host = "raw.githubusercontent.com" if raw else "api.github.com"
    connection = http.client.HTTPSConnection(host, timeout=12)
    try:
        connection.request("GET", path, headers={"User-Agent": "TeleOS-Game-Gallery-check"})
        response = connection.getresponse()
        if response.status in (403, 408, 425, 429) or response.status >= 500:
            raise Unavailable(f"HTTP {response.status} from {host}. Try again later.")
        require(response.status == 200, f"HTTP {response.status} from {host}. Check the public source and pin.")
        length = response.length
        require(length is None or length <= limit, f"Response from {host} exceeds {limit} bytes")
        data = response.read(limit + 1)
        if length is not None and len(data) < length:
            raise Unavailable(f"Incomplete response from {host}")
        require(len(data) <= limit, f"Response from {host} exceeds {limit} bytes")
        if raw:
            return data
        result = json.loads(data)
        if not isinstance(result, dict):
            raise Unavailable("Incomplete GitHub response")
        return result
    except (http.client.HTTPException, OSError, ValueError, RecursionError) as exc:
        raise Unavailable(f"Could not read {host} ({type(exc).__name__})") from exc
    finally:
        connection.close()


def source_tree(item, get):
    repo = "/repos/" + item.repo
    info = get(repo, MIB)
    owner, number = item.identity
    if not isinstance(info.get("owner"), dict):
        raise Unavailable("GitHub did not provide owner metadata")
    require(info.get("private") is False and info.get("visibility") == "public"
            and not info.get("disabled") and str(info.get("full_name")).lower() == item.repo.lower()
            and info.get("id") == number and info["owner"].get("id") == owner,
            "Public GitHub repository or owner differs from review")
    commit = get(repo + "/git/commits/" + item.commit, MIB)
    if not isinstance(commit.get("tree"), dict):
        raise Unavailable("GitHub did not provide the commit tree")
    tree_id = commit["tree"].get("sha")
    require(commit.get("sha") == item.commit and isinstance(tree_id, str) and PIN.fullmatch(tree_id),
            "Wrong pinned commit")
    result = get(repo + "/git/trees/" + tree_id + "?recursive=1", 8 * MIB)
    require(result.get("sha") == tree_id, "Unexpected Git tree for pinned commit")
    nodes = result.get("tree")
    if (result.get("truncated") is not False or not isinstance(nodes, list) or
            any(not isinstance(n, dict) or not isinstance(n.get("path"), str) for n in nodes)):
        raise Unavailable("GitHub did not provide a complete tree")
    return {n["path"]: n for n in nodes}


def blob(tree, path, limit=None):
    record = tree.get(path, {})
    size = record.get("size")
    require(record.get("type") == "blob" and record.get("mode") in ("100644", "100755")
            and isinstance(size, int) and size > 0 and (limit is None or size <= limit),
            f"Missing, linked, empty or oversized file at {path}")
    return record


def check_package(data, item, tree, prefix):
    filename, limit = PACKAGES[item.kind]
    require(0 < len(data) <= limit, f"Expected {filename} up to {limit} bytes")
    root = xml(data)
    require(root.tag == item.kind and root.get("schema") == "1" and root.get("id") == item.package_id,
            f"Wrong {filename} schema or ID")
    minimum = minimum_version(root)
    details = one(root, "shopListing")
    if details is not None:
        fields = {"icon", "screenshot", "minimumAge", "requirement", "detail"}
        if item.kind == "controller":
            fields.update(("developer", "description"))
            field(details, "developer", 100, False)
            field(details, "description", 480, False)
        structure(details, children=fields)
        require(len(details), "Empty shop listing")
        age = field(details, "minimumAge", 2, False, trim=False)
        require(age is None or re.fullmatch(r"0|[1-9][0-9]?", age), "Invalid recommended minimum age")
        for tag in ("requirement", "detail"):
            lines = details.findall(tag)
            require(len(lines) <= 8, f"Too many <{tag}> elements")
            for line in lines:
                require(not len(line) and set(line.attrib) == ({"name"} if tag == "detail" else set()),
                        f"Invalid <{tag}>")
                if tag == "detail":
                    plain(line.get("name"), 48, "detail name")
                plain(line.text or "", 160, tag)
        icon = one(details, "icon")
        if icon is not None:
            structure(icon, ("src",))
            blob(tree, prefix + relative(icon.get("src"), image=True), 4 * MIB)
        for path, _ in screenshots(details):
            blob(tree, prefix + path, 4 * MIB)
    # Curated repository paths start at the pinned repository root, even
    # for a nested game. Gallery assets are checked offline in check_media.
    if item.picture_source == "repository":
        for path, _ in item.pictures:
            blob(tree, path, 4 * MIB)
    return root, minimum


def check_game(data, item, tree, prefix):
    game, minimum = check_package(data, item, tree, prefix)
    field(game, "title", 80)
    for key, size in (("developer", 100), ("description", 480), ("genre", 40), ("controls", 360)):
        field(game, key, size, False)
    policy = field(game, "updatePolicy", 16, False)
    require(policy in POLICIES and "updatePolicy" not in game.attrib, "Invalid cartridge update policy")
    # Gallery pins must identify a version even for legacy and commit policies.
    release = field(game, "version", 32)
    version(release)
    runtime = one(game, "runtime", True)
    network = runtime.get("network", "offline")
    require(runtime.get("type") == "web" and network in ("offline", "https")
            and runtime.get("suspension", "managed") in ("managed", "cooperative"), "Invalid web runtime")
    players = one(game, "players")
    if players is not None:
        low, high = players.get("min", "1"), players.get("max", "1")
        require(low in "1234" and high in "1234" and len(low) == len(high) == 1 and low <= high,
                "Invalid player range")

    root = runtime.get("root", ".")
    site = prefix if root == "." else prefix + relative(root) + "/"
    entry = relative(runtime.get("entry", "index.html"))
    require(entry.lower().endswith((".html", ".htm")), "Expected an HTML game entry")
    blob(tree, site + entry)
    log = one(game, "developerLog")
    if log is not None:
        page = relative(log.get("src", ""))
        require(page != entry and page.lower().endswith((".htm", ".html")), "Invalid developer log")
        blob(tree, site + page)

    cover = one(game, "icon")
    if cover is not None and "src" in cover.attrib:
        blob(tree, prefix + relative(cover.get("src"), image=True), 4 * MIB)
    return release, minimum, f"{network} runtime"


DIRECTIONS = {"up", "down", "left", "right"}
TRIGGERS = {"leftTrigger", "rightTrigger"}
BUTTONS = {"south", "east", "west", "north", "leftShoulder", "rightShoulder", "view", "menu",
           "leftStick", "rightStick", "capture", *TRIGGERS, *DIRECTIONS}
AXES = {"leftX", "leftY", "rightX", "rightY"}


def attribute(node, key, fallback="", limit=120):
    return plain(node.get(key, fallback).strip(), limit, key)


def check_mapping(root):
    for tag, keys in (("buttons", BUTTONS), ("axes", AXES)):
        mapping = one(root, tag)
        if mapping is None:
            continue
        structure(mapping, optional=keys)
        used = set()
        for name in keys:
            # Implicit assignments still reserve the original input.
            source = attribute(mapping, name, name)
            if tag == "axes":
                source = source.removeprefix("-")
            elif source == "none":
                continue
            require(source in keys and source not in used and (name == "capture" or source != "capture"),
                    f"Invalid, reserved or duplicate source in <{tag}>")
            used.add(source)


def number(node, key, low, high, fallback=None):
    value = attribute(node, key, "" if fallback is None else str(fallback))
    require(re.fullmatch(r"[+-]?[0-9]+|0[xX][+-]?[0-9a-fA-F]+", value), f"Invalid integer in {key}")
    n = int(value[2:], 16) if value.lower().startswith("0x") else int(value)
    require(low <= n <= high, f"Out-of-range {key} on <{node.tag}>")
    return n


def check_hid(root):
    device = one(root, "device", True)
    structure(device, ("vendorID", "productID", "product", "transport", "usage"))
    number(device, "vendorID", 1, 65535)
    number(device, "productID", 0, 65535)
    attribute(device, "product")
    require(attribute(device, "transport") in ("USB", "Bluetooth", "Bluetooth Low Energy")
            and attribute(device, "usage") in ("gamepad", "joystick"), "Invalid HID device")

    report = one(root, "report", True)
    structure(report, ("id", "bytes"), ("button", "hat", "axis", "trigger"))
    require(len(report), "An input report must map at least one control")
    numbered = number(report, "id", 0, 255) != 0
    length = number(report, "bytes", 2 if numbered else 1, 512)
    # The first byte of a numbered report belongs to its report ID.
    occupied = 255 if numbered else 0
    mapped = set()
    for node in report:
        offset = number(node, "byte", 0, length - 1)
        name = "hat" if node.tag == "hat" else attribute(node, "name")
        targets = DIRECTIONS if name == "hat" else {name}
        require(mapped.isdisjoint(targets), "Duplicate HID control")
        mapped.update(targets)
        if node.tag == "button":
            structure(node, ("name", "byte", "bit"))
            require(name in BUTTONS or name == "home", "Unknown HID button")
            mask = 1 << number(node, "bit", 0, 7)
        elif node.tag == "hat":
            structure(node, ("byte",), optional=("shift", "first"))
            number(node, "first", 0, 1, 0)
            mask = 15 << number(node, "shift", 0, 4, 0)
        elif node.tag == "trigger":
            structure(node, ("name", "byte"), optional=("min", "max"))
            require(name in TRIGGERS and number(node, "min", 0, 255, 0) < number(node, "max", 0, 255, 255),
                    "Invalid trigger or range")
            mask = 255
        else:
            structure(node, ("name", "byte", "format"), optional=("min", "max", "center", "invert"))
            fmt = attribute(node, "format")
            require(name in AXES and fmt in ("u8", "s8", "u16le", "s16le", "u16be", "s16be"),
                    "Invalid HID axis or format")
            mask = 255 if fmt.endswith("8") else 65535
            low = 0 if fmt.startswith("u") else -(mask + 1) // 2
            high = low + mask
            lo = number(node, "min", low, high, low)
            hi = number(node, "max", low, high, high)
            mid = number(node, "center", low, high, lo + (hi - lo + 1) // 2)
            require(lo < mid < hi and attribute(node, "invert", "false") in ("true", "false"),
                    "Invalid HID axis calibration")
        mask <<= offset * 8
        require(mask.bit_length() <= length * 8 and not mask & occupied,
                "Overlapping or out-of-bounds HID input")
        occupied |= mask


def check_controller(data, item, tree, prefix):
    profile, minimum = check_package(data, item, tree, prefix)
    controller_id(profile.get("id"))
    driver = attribute(profile, "driver")
    require(driver in ("gamecontroller", "hid"), "Only personal input mappings are allowed")
    children = {"match", "repository", "shopListing", MINIMUM}
    children.update(("buttons", "axes") if driver == "gamecontroller" else ("device", "report"))
    structure(profile, ("schema", "id", "name", "version", "driver", "layout"), children, ("updatePolicy",))
    name = attribute(profile, "name", limit=64)
    require(not name.startswith(".") and len(name.encode()) <= 240 and not set(name) & set("/\\:"),
            "Invalid controller folder name")
    release = attribute(profile, "version", limit=24)
    version(release)
    require(profile.get("updatePolicy") in POLICIES, "Invalid controller update policy")
    require(attribute(profile, "layout") in ("standard", "switch"), "Invalid controller layout")
    repo = field(profile, "repository", 240, False)
    if repo:
        slug(repo)
    matches = set()
    for match in profile.findall("match"):
        structure(match, optional=("vendor", "category"))
        require(len(match.attrib) == 1, "Supply exactly one vendor or category")
        key = next(iter(match.attrib))
        rule = key, attribute(match, key)
        require(rule not in matches, "Duplicate controller match")
        matches.add(rule)
    if driver == "gamecontroller":
        require(matches, "A GameController mapping needs a match")
        check_mapping(profile)
    else:
        check_hid(profile)
    return release, minimum, f"{driver} input mapping"


def upstream(entries, get=request):
    sources = {}
    for item in entries:
        sources.setdefault((item.repo.lower(), item.commit), []).append(item)
    remaining = 16 * MIB
    for group in sources.values():
        item = group[0]
        print(f"Checking {item.repo} at {item.commit}", flush=True)
        tree = source_tree(item, get)
        for item in group:
            prefix = item.folder + "/" if item.folder else ""
            filename, limit = PACKAGES[item.kind]
            path = prefix + filename
            record = blob(tree, path, min(remaining, limit))
            remaining -= record["size"]
            data = get(f"/{item.repo}/{item.commit}/{quote(path)}", record["size"], raw=True)
            header = f"blob {len(data)}\0".encode("ascii")
            require(len(data) == record["size"] and hashlib.sha1(header + data).hexdigest() == record.get("sha"),
                    "Manifest bytes differ from the pinned Git tree")
            verify = check_game if item.kind == "cartridge" else check_controller
            release, minimum, summary = verify(data, item, tree, prefix)
            requirement = f", requires TeleOS {minimum}+" if minimum else ""
            print(f"Verified {item.package_id} {release} with {summary}{requirement}")


def check_moves(data, entries):
    rows = [{"id": item.package_id, "kind": item.kind, "commit": item.commit,
             "url": "https://github.com/" + item.repo,
             "owner": str(item.identity[0]), "repository": str(item.identity[1]),
             **({"subdirectory": item.folder} if item.folder else {})} for item in entries]
    try:
        paths = source_moves.validate(data, GALLERY["id"], rows)
    except ValueError as exc:
        raise Invalid(str(exc)) from exc
    return paths


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--upstream", action="store_true", help="Also verify public identities and pinned files")
    args = parser.parse_args()
    try:
        entries = catalog(local(MANIFEST, 256 * 1024))
        paths = check_moves(local(source_moves.FILENAME, source_moves.LIMIT), entries)
        check_media(entries)
        print(f"Verified source declarations for {len(paths)} game(s)")
        print(f"Structure passed for {len(entries)} distinct packages", flush=True)
        if args.upstream:
            upstream(entries)
        return 0
    except (Invalid, OSError) as exc:
        print(f"INVALID — {exc}", file=sys.stderr)
        return 1
    except Unavailable as exc:
        print(f"UNAVAILABLE — {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
