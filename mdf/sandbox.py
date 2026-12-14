"""Policy for agent-written SwiftUI. The fixed lab project (no packages, no scripts) and the
isolated workspace are the real boundary; this static check blocks the obvious escapes.
A Simulator app runs as a macOS process with the user's file access, so file, network and
process APIs are refused even though the lab never needs them."""
import re
from .design import require

VERSION = 1
MAX_FILES = 40
MAX_BYTES = 400_000
# MapKit is allowed for map display (Apple tiles only); search, routing, geocoding and the
# user's location stay blocked below.
IMPORTS = {"SwiftUI", "Charts", "Observation", "Foundation", "UIKit", "CoreGraphics", "Combine", "MapKit"}
# ponytail: token deny-list, not a Swift parser. A denied word inside a string literal is
# refused too; rename the text. Upgrade to a SwiftSyntax pass if false positives hurt.
DENY = {
    "file access": r"\b(?:FileManager|FileHandle|NSFileManager|fopen|freopen|opendir|NSHomeDirectory|NSTemporaryDirectory)\b"
                   r"|\b(?:Data|String|NSData|NSString|NSDictionary|NSArray)\s*\(\s*contentsOf|contentsOfFile|fileURLWithPath|\.write\s*\(\s*to\s*:|\bBundle\s*\(\s*(?:path|url)\b",
    "network": r"\b(?:URLSession|URLRequest|NSURLConnection|AsyncImage|WKWebView|NWConnection|socket|"
               r"MKLocalSearch\w*|MKDirections\w*|MKLookAround\w*|CLGeocoder|MKReverseGeocoder|MKMapItem\.forCurrentLocation)\b",
    "location": r"\b(?:CLLocationManager|UserAnnotation|MapUserLocationButton|requestWhenInUseAuthorization)\b",
    "external navigation": r"\b(?:openURL|Link\s*\(|UIApplication\s*\.\s*shared\s*\.\s*open)",
    "process": r"\b(?:Process|NSTask|posix_spawn\w*|execv\w*|popen|ProcessInfo|getenv|setenv)\b",
    "dynamic code": r"\b(?:dlopen|dlsym|NSClassFromString|NSSelectorFromString|unsafeBitCast|Unsafe\w*Pointer)\b"
                    r"|@_silgen_name|@_cdecl|@_dynamicReplacement",
    "shared storage": r"\bUserDefaults\s*\(\s*suiteName|\bUIPasteboard\b|\bKeychain\w*|\bSecItem\w*",
}
IMPORT = re.compile(r"^\s*(?:@\w+\s+)*import\s+(?:(?:struct|class|enum|protocol|func|var|let|typealias)\s+)?([A-Za-z_][\w]*)", re.M)
COMMENTS = re.compile(r"//[^\n]*|/\*.*?\*/", re.S)


def check(files):
    """Return one Swift source with imports hoisted. Raise on any policy violation."""
    require(isinstance(files, dict) and 1 <= len(files) <= MAX_FILES, "creative source needs 1..40 files")
    total = 0
    imports, bodies = set(), []
    for name, text in sorted(files.items()):
        require(isinstance(name, str) and re.fullmatch(r"[A-Za-z][A-Za-z0-9_]{0,60}\.swift", name), "unsafe file name " + str(name)[:64])
        require(isinstance(text, str) and "\x00" not in text, "invalid source " + name)
        total += len(text.encode())
        require(total <= MAX_BYTES, "creative source over 400 KB")
        code = COMMENTS.sub(" ", text)
        for module in IMPORT.findall(code):
            require(module in IMPORTS, f"{name}: import {module} is not allowed in the lab")
            imports.add(module)
        for reason, pattern in DENY.items():
            hit = re.search(pattern, code)
            require(not hit, f"{name}: {reason} API not allowed in the lab ({hit.group(0).strip() if hit else ''})")
        require(not re.search(r"^\s*#\s*(?:sourceLocation|filePath|file)\b", code, re.M), name + ": compiler directive not allowed")
        bodies.append(f"// MARK: {name}\n" + IMPORT.sub("", text))
    joined = "\n".join(bodies)
    require(len(re.findall(r"@main\b", COMMENTS.sub(" ", joined))) == 1, "exactly one @main App is required")
    header = "".join(f"import {m}\n" for m in sorted(imports | {"SwiftUI"}))
    return header + "\n" + joined


STEPS = {"screenshot", "tap", "longPress", "swipe", "drag", "type", "adjust", "expect", "back", "keyboard", "unverified"}
ID = r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}"


def journey(steps, *, single=False):
    """Validate a declarative interaction journey. Returns (screens, unverified)."""
    minimum = 1 if single else 2
    require(isinstance(steps, list) and minimum <= len(steps) <= 80, f"journey needs {minimum}..80 steps")
    require(steps[0].get("do") == "screenshot" if isinstance(steps[0], dict) else False, "journey starts with a screenshot of the root")
    screens, unverified = [], []
    for step in steps:
        require(isinstance(step, dict) and step.get("do") in STEPS, "unknown journey step")
        do = step["do"]
        keys = {"do", "screen", "id", "to", "direction", "text", "exists", "label", "duration", "visible", "what", "value"}
        require(step.keys() <= keys, "unknown journey field")
        if do == "screenshot":
            screen = step.get("screen")
            require(isinstance(screen, str) and re.fullmatch("[a-z][a-z0-9-]{0,48}", screen), "screenshot needs a screen id")
            screens.append(screen)
        elif do == "unverified":
            what = step.get("what")
            require(isinstance(what, str) and 0 < len(what) <= 300, "describe the unverified behavior")
            unverified.append(what)
        elif do not in ("back", "keyboard"):
            require(isinstance(step.get("id"), str) and re.fullmatch(ID, step["id"]), do + " needs an accessibility id")
        if do == "drag":
            require(isinstance(step.get("to"), str) and re.fullmatch(ID, step["to"]), "drag needs a target id")
        if do == "swipe":
            require(step.get("direction") in ("up", "down", "left", "right"), "swipe direction")
        if do == "type":
            require(isinstance(step.get("text"), str) and 0 < len(step["text"]) <= 200, "type needs text")
        if do == "adjust":
            require(type(step.get("value")) in (int, float) and 0 <= step["value"] <= 1, "adjust needs a slider value 0..1")
        if "duration" in step:
            require(type(step["duration"]) in (int, float) and 0.2 <= step["duration"] <= 5, "duration 0.2..5 s")
        if "label" in step:
            require(isinstance(step["label"], str) and len(step["label"]) <= 200, "invalid label")
    require(len(screens) >= minimum, "journey needs at least two screenshots")
    return screens, unverified


def swift_test(steps):
    """XCUITest from validated steps. Ids are regex-safe; free text goes through base64."""
    import base64
    def text(value):
        return 'String(decoding: Data(base64Encoded: "' + base64.b64encode(value.encode()).decode() + '")!, as: UTF8.self)'
    lines = []
    shot = 0
    for step in steps:
        do, el = step["do"], 'find("' + step.get("id", "") + '")'
        target = '"' + step.get("id", "") + '"'
        if do == "screenshot":
            lines += [f'XCTAssertTrue(find("screen.{step["screen"]}").waitForExistence(timeout: 8), "expected screen {step["screen"]}")',
                      f'shot("{shot}-{step["screen"]}")']
            shot += 1
        elif do == "tap":
            lines.append(f"reveal({target}).tap()")
        elif do == "longPress":
            lines.append(f'reveal({target}).press(forDuration: {float(step.get("duration", 1.0))})')
        elif do == "swipe":
            lines.append(f'reveal({target}).swipe{step["direction"].capitalize()}()')
        elif do == "adjust":
            lines.append(f'reveal({target}).adjust(toNormalizedSliderPosition: {float(step["value"])})')
        elif do == "drag":
            lines.append(f'reveal({target}).press(forDuration: 0.6, thenDragTo: find("{step["to"]}"))')
        elif do == "type":
            lines += [f"reveal({target}).tap()", f'app.typeText({text(step["text"])})']
        elif do == "expect":
            if step.get("exists", True):
                lines.append(f'XCTAssertTrue({el}.waitForExistence(timeout: 8), "expected {step["id"]}")')
            else:
                lines.append(f'XCTAssertTrue({el}.waitForNonExistence(timeout: 8), "expected no {step["id"]}")')
            if "label" in step:
                lines.append(f'XCTAssertEqual({el}.label, {text(step["label"])})')
        elif do == "back":
            lines.append("app.navigationBars.buttons.element(boundBy: 0).tap()")
        elif do == "keyboard":
            lines.append(f'XCTAssertEqual(app.keyboards.count > 0, {"true" if step.get("visible", True) else "false"})')
    body = "\n        ".join(lines)
    return """import XCTest

final class FlowTests: XCTestCase {
    let app = XCUIApplication()

    // SwiftUI copies a container identifier to its children: take the outermost match.
    func find(_ id: String) -> XCUIElement { app.descendants(matching: .any).matching(identifier: id).firstMatch }

    func reveal(_ id: String) -> XCUIElement {
        let element = find(id)
        XCTAssertTrue(element.waitForExistence(timeout: 8), "missing " + id + ". Check whether a parent screen identifier overrides this control.")
        for _ in 0..<5 where !element.isHittable { app.swipeUp() }
        return element
    }

    func shot(_ name: String) {
        let attachment = XCTAttachment(data: XCUIScreen.main.screenshot().pngRepresentation, uniformTypeIdentifier: "public.png")
        attachment.name = "MDFShot-" + name
        attachment.lifetime = .keepAlways
        add(attachment)
    }

    @MainActor func testMainFlow() throws {
        continueAfterFailure = false
        app.launchArguments = ["-AppleLanguages","(MDF_LANGUAGE)","-AppleLocale","MDF_LOCALE"]
        app.launch()
        """ + body + """
    }
}
"""


CONTROL_FIELDS = "id purpose implementation kind convention a11y"


def controls(items, source, refs):
    """Static half of the native component audit: claims must match the source."""
    from .design import fields
    require(isinstance(items, list) and 1 <= len(items) <= 60, "declare 1..60 controls")
    seen = set()
    code = COMMENTS.sub(" ", source)
    for c in items:
        fields(c, CONTROL_FIELDS)
        require(c["id"] not in seen, "duplicate control " + c["id"])
        seen.add(c["id"])
        require(c["kind"] in ("system", "custom"), c["id"] + ": kind is system or custom")
        require(isinstance(c.get("states"), list) and c["states"] and all(isinstance(x, str) for x in c["states"]),
                c["id"] + ": list interaction states")
        require(set(c.get("refs", [])) <= refs, c["id"] + ": unknown reference")
        impl = c["implementation"].strip()
        require(re.fullmatch(r"\.?[A-Za-z][\w.]{0,60}", impl), c["id"] + ": implementation is an API name, e.g. Toggle or .swipeActions")
        require(re.search(r"(?<![\w])" + re.escape(impl) + r"\b", code), f'{c["id"]}: {impl} not found in source')
        if c["kind"] == "custom":
            require(isinstance(c.get("customReason"), str) and len(c["customReason"].strip()) >= 12,
                    c["id"] + ": custom control needs a product reason")
    return items


def artwork(images):
    """Embed a small, decoded and re-encoded local PNG set. No host paths or runtime I/O."""
    import base64
    import io
    require(isinstance(images, dict) and 1 <= len(images) <= 8, "provide 1..8 local PNGs")
    try:
        from PIL import Image
    except ImportError:
        raise ValueError("Pillow required for local PNGs") from None
    lines = ["enum MDFImages {"]
    total = 0
    for key, value in sorted(images.items()):
        require(re.fullmatch("[a-z][A-Za-z0-9]{0,39}", key) and isinstance(value,str)
                and len(value) <= 500_000, "invalid local PNG name or size")
        try:
            raw = base64.b64decode(value,validate=True)
            with Image.open(io.BytesIO(raw), formats=["PNG"]) as im:
                require(max(im.size) <= 2048 and not im.is_animated, "static PNG up to 2048 px required")
                clean = im.convert("RGBA")
                clean.info.clear()
                buf = io.BytesIO()
                clean.save(buf,format="PNG")
        except (OSError, Image.DecompressionBombError, ValueError) as exc:
            raise ValueError("invalid local PNG "+key) from exc
        encoded = base64.b64encode(buf.getvalue()).decode()
        total += len(encoded)
        require(total <= 500_000, "local PNGs exceed embedded image budget")
        lines.append(f'    static var img_{key}: Image {{ Image(uiImage: UIImage(data: Data(base64Encoded: "{encoded}")!)!) }}')
    return "\n".join(lines+["}",""])
