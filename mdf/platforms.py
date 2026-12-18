"""Two native platforms per run: one product identity, each platform in its own idiom.

A direction keeps content, information structure, data encoding, copy and brand palette shared, and
chooses navigation, type, icons, surfaces, motion and every component per platform. Android renders are
pending keys "<direction>@android" beside the iOS render of the same direction."""
import re
from .design import fields, require

SUFFIX = "@android"
IDIOM = "navigation typography iconography surface motion"
FRAMEWORK = {"ios": "SwiftUI", "android": "Jetpack Compose"}
# API names that belong to the other platform. A role mapped to one of these copies the wrong idiom.
IOS_ONLY = ("TabView", "Picker", "confirmationDialog", "swipeActions", "contextMenu", "searchable", "glassEffect",
            "Liquid Glass", "SF Symbol", "NavigationStack", "NavigationSplitView", "ActionSheet", "Gauge", "Toggle",
            "UISegmentedControl", "presentationDetents", "toolbar")
ANDROID_ONLY = ("FloatingActionButton", "FAB", "Snackbar", "NavigationBar", "NavigationRail", "ModalBottomSheet",
                "Scaffold", "TopAppBar", "SegmentedButton", "FilterChip", "SwipeToDismissBox", "DropdownMenu",
                "Material Symbols", "Material 3", "BottomAppBar", "ExposedDropdownMenu")
API = re.compile(r"\.?[A-Za-z_][A-Za-z0-9_]*")


def active(s):
    """Platforms of a run started with platformPolicy, iOS first. Empty for older runs: one framework as before."""
    if not s.get("platformPolicy"):
        return []
    chosen = s["options"].get("platforms")
    if chosen:
        return chosen
    framework = s["options"].get("framework")
    if framework:
        return ["android" if framework == "compose" else "ios"]
    if s.get("classification") == "greenfield":
        return ["ios", "android"]
    return [p for p, f in FRAMEWORK.items() if f in s.get("targets", [])]


def dual(s):
    return len(active(s)) == 2


def split(key):
    """'calm@android' -> ('calm', 'android'); 'calm' -> ('calm', None)."""
    return (key[:-len(SUFFIX)], "android") if key.endswith(SUFFIX) else (key, None)


def framework(s, key):
    """Target for a creative render: Android keys build Compose, plain keys build SwiftUI in a two-platform run."""
    _, platform = split(key or "")
    if platform:
        return "compose"
    if dual(s):
        return "swiftui"
    return None


def api(name):
    match = API.match(name.strip().strip("`"))
    return match.group(0).lstrip(".") if match else ""


def foreign(text, names):
    """Exact API tokens, or phrases such as 'Liquid Glass', so DatePicker never matches Picker."""
    tokens = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", text))
    return [n for n in names if (n in text if " " in n else n in tokens)]


def validate(d):
    """Each direction adapts to both platforms and maps every UI role to a native component on each."""
    p = d.get("platforms")
    require(isinstance(p, dict) and p.keys() == {"ios", "android"},
            d["id"] + ": platforms describes ios and android separately")
    for name in ("ios", "android"):
        fields(p[name], IDIOM)
    fields(p["android"], "differs")
    require(len(p["android"]["differs"].split()) >= 6,
            d["id"] + ": platforms.android.differs names at least one layout or navigation difference from iOS, not only components")
    roles = d.get("components")
    require(isinstance(roles, list) and len(roles) >= 1,
            d["id"] + ": components maps each UI role on the task screens to a native component per platform")
    seen = set()
    for r in roles:
        fields(r, "role ios android reason")
        key = r["role"].strip().casefold()
        require(key not in seen, d["id"] + ": duplicate role " + r["role"])
        seen.add(key)
        require(api(r["ios"]) and api(r["android"]),
                d["id"] + ": start each component with its API name, for example SegmentedButton or .swipeActions")
        wrong = foreign(r["android"], IOS_ONLY)
        require(not wrong, f'{d["id"]}: role {r["role"]} uses iOS {", ".join(wrong)} on Android; choose the Material component')
        wrong = foreign(r["ios"], ANDROID_ONLY)
        require(not wrong, f'{d["id"]}: role {r["role"]} uses Android {", ".join(wrong)} on iOS; choose the iOS component')
    nav = d["platforms"]["android"]["navigation"]
    require(not foreign(nav, ("Liquid Glass", "glass tab", "TabView", "glassEffect")),
            d["id"] + ": Android navigation follows Material 3, not the iOS glass tab bar")


def pending(items, s):
    """iOS then Android for each direction, so a comparison never waits on the last platform of every direction."""
    if not dual(s):
        return [d["id"] for d in items]
    return [k for d in items for k in (d["id"], d["id"] + SUFFIX)]


def check_source(direction, platform, source):
    """Every declared component appears in the rendered source of that platform."""
    tokens = set(re.findall(r"[A-Za-z_][A-Za-z0-9_]*", source))
    missing = [r["role"] for r in direction.get("components", []) if api(r[platform]) not in tokens]
    require(not missing, f"{direction['id']} {platform}: declared components missing from source for " + ", ".join(missing))


def review(s, packet, report):
    """The critic judges each platform against its own idiom and whether both read as one product."""
    if not packet.get("platforms"):
        return
    fit = report.get("platformFit")
    directions = {f["direction"] for f in packet["frames"].values()}
    require(isinstance(fit, dict) and fit.keys() == directions,
            "platformFit: for every direction {ios, android, sameProduct}")
    for item in fit.values():
        fields(item, "ios android sameProduct")
