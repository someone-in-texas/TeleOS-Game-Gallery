"""TeleOS Source Moves v1. Pure, offline publisher checks shared with Gallery."""
import re
import unicodedata
from xml.etree import ElementTree as ET

FILENAME = "TeleOS-Source-Moves.xml"
LIMIT = 64 * 1024
HEADER = re.compile(
    r"""^<\?xml\s+version\s*=\s*["']1\.0["'](?:\s+encoding\s*=\s*["'](?i:utf-8)["'])?"""
    r"""(?:\s+standalone\s*=\s*["'](?:yes|no)["'])?\s*\?>""")
NUMBER = re.compile(r"[1-9][0-9]{0,18}")
ADDRESS = re.compile(r"https://github\.com/([A-Za-z0-9-]{1,39})/([A-Za-z0-9_.-]{1,100})")


def require(condition, message):
    if not condition:
        raise ValueError(FILENAME + " — " + message)


def plain(value):
    return (value.strip() == value and value and
            not any(unicodedata.category(ch) in {"Cc", "Cf", "Zl", "Zp"} for ch in value))


def identifier(value):
    return len(value) <= 120 and all(re.fullmatch("[a-z][a-z0-9-]{0,62}", part)
                                     and not part.endswith("-") for part in value.split("."))


def endpoint(attrs):
    """A repository root has no subdirectory attribute. Paths are case-sensitive."""
    fields = {"url", "owner", "repository"}
    require(set(attrs) in (fields, fields | {"subdirectory"}), "check the source attributes")
    match = ADDRESS.fullmatch(attrs["url"])
    require(match, "use a direct HTTPS GitHub URL")
    owner, repo = match.groups()
    require(owner.strip("-") == owner and "--" not in owner and repo.strip(".") == repo
            and not repo.lower().endswith(".git"), "use a canonical GitHub URL")
    for key in ("owner", "repository"):
        require(NUMBER.fullmatch(attrs[key]) and int(attrs[key]) < 2**63, "invalid numeric identity")
    path = attrs.get("subdirectory")
    if path is not None:
        parts = path.split("/")
        require(plain(path) and path == unicodedata.normalize("NFC", path)
                and len(path.encode()) <= 1024 and len(parts) <= 64 and not set("\\:%?#") & set(path)
                and all(plain(p) and p[0] not in ".~" and len(p.encode()) <= 255 for p in parts),
                "use a canonical relative path or omit it for the repository root")
    return (attrs["url"].lower(), attrs["owner"], attrs["repository"], path)


class PlainElements(ET.TreeBuilder):
    def start_ns(self, prefix, uri):
        raise ValueError(FILENAME + " — namespaces are unsupported")


def validate(data, shop_id, listings, previous=None):
    """Return ordered paths by ID. Listings are deduplicated by the catalog reader."""
    require(0 < len(data) <= LIMIT, "use a nonempty document up to 64 KiB")
    text = data.decode("utf-8-sig")
    declaration = HEADER.match(text[:256])
    body = text[declaration.end():] if declaration else text
    require("\0" not in text and "\ufeff" not in text and "<!" not in body and "<?" not in body,
            "expected plain UTF-8 XML 1.0")
    try:
        root = ET.fromstring(text, parser=ET.XMLParser(target=PlainElements()))
    except ET.ParseError as error:
        raise ValueError(FILENAME + " — malformed XML") from error
    require(root.tag == "sourceMoves" and root.attrib == {"format": "1", "shop": shop_id}
            and "." in shop_id and identifier(shop_id), "check the format and shop ID")
    require(1 <= len(root) <= 128, "use one to 128 moves")
    paths, names, numbers, people, owners, claimed = {}, {}, {}, {}, {}, {}

    def bind(item_id, source):
        address, owner, repo, path = source
        login = address.split("/")[3]
        require(names.setdefault(address, (owner, repo)) == (owner, repo)
                and numbers.setdefault(repo, address) == address
                and people.setdefault(login, owner) == owner and owners.setdefault(owner, login) == login,
                "an address or numeric GitHub identity changed")
        require(claimed.setdefault((address, path), item_id) == item_id, "a source belongs to another ID")

    whitespace = " \t\r\n"
    for child in root.iter():
        require((child.tag == "reason" or not (child.text or "").strip(whitespace))
                and not (child.tail or "").strip(whitespace), "unexpected text")
    for node in root:
        item_id = node.get("id", "")
        require(node.tag == "move" and node.attrib == {"id": item_id, "kind": "cartridge"}
                and identifier(item_id), "specify a cartridge and stable ID")
        require([n.tag for n in node] in (["from", "to"], ["from", "to", "reason"])
                and all(not len(n) for n in node), "use from, to and an optional reason in order")
        if len(node) == 3:
            reason = node[2].text or ""
            require(not node[2].attrib and plain(reason) and len(reason) <= 240, "use a short plain reason")
        old, new = (endpoint(n.attrib) for n in node[:2])
        bind(item_id, old)
        bind(item_id, new)
        chain = paths.setdefault(item_id, [old])
        require(len(chain) <= 8 and old == chain[-1] and new not in chain,
                "use one forward path of up to eight moves per game")
        chain.append(new)
    for item_id, path in (previous or {}).items():
        require(paths.get(item_id, [])[:len(path)] == path,
                "retain all earlier moves in order")
    for listing in listings:
        item_id = listing.get("id")
        attrs = {k: listing[k] for k in ("url", "owner", "repository", "subdirectory") if k in listing}
        if "url" in attrs:
            key = (attrs["url"].lower(), attrs.get("subdirectory"))
            require(key not in claimed or claimed[key] == item_id, "a source was reused by a different listing")
            if key[0] in names and "owner" in attrs:
                require((attrs["owner"], attrs.get("repository")) == names[key[0]],
                        "a listing changed a known identity")
            if attrs.get("repository") in numbers:
                require(numbers[attrs["repository"]] == key[0], "a listing changed a known address")
        if item_id in paths:
            pin = listing.get("commit", "")
            require(listing["kind"] == "cartridge" and re.fullmatch("[a-f0-9]{40}", pin) and pin != "0" * 40
                    and endpoint(attrs) == paths[item_id][-1], "the active listing must pin the final destination")
    return paths
