"""Estimate the dominant flat surface from the two side margins of a screenshot."""
from collections import Counter
from io import BytesIO


def sample(raw):
    try:
        from PIL import Image
    except ImportError:
        return None
    try:
        with Image.open(BytesIO(raw)) as im:
            w,h=im.size
            if w<96 or h<160 or w*h>20_000_000:
                return None
            width=max(1,w//32)
            edges=Counter()
            for left in (0,w-width):
                crop=im.crop((left,h//8,left+width,h-h//8)).convert("RGB")
                edges.update(crop.getdata() if not hasattr(crop,"get_flattened_data") else crop.get_flattened_data())
    except (OSError,Image.DecompressionBombError):
        return None
    color,count=edges.most_common(1)[0]
    return dict(hex="#%02X%02X%02X"%color,share=round(count/sum(edges.values()),4))


def rgb(value):
    return tuple(bytes.fromhex(value[1:]))


def ivory(value,gap=8):
    r,g,b=rgb(value)
    return min(r,g,b)>=210 and r>=g>=b and gap<=r-b<=45


def close(a,b):
    return max(abs(x-y) for x,y in zip(rgb(a),rgb(b)))<=10


def declared(palette):
    for role in ("background","canvas","page","paper","base","surface","bg"):
        if role in palette:
            return palette[role].upper()


def repeated(a,b):
    return close(a,b) or (ivory(a) and ivory(b))


def measure(frames, load):
    """Hints compare distinct directions on the same screen, never two states of one app."""
    by_screen={}
    for key,frame in frames.items():
        info=sample(load(key))
        if not info:
            continue
        frame["marginColor"]=info
        if info["share"]>=.60:
            by_screen.setdefault(frame["screen"],[]).append(frame)
    for group in by_screen.values():
        for frame in group:
            same={x["direction"] for x in group if x["direction"]!=frame["direction"]
                  and repeated(frame["marginColor"]["hex"],x["marginColor"]["hex"])}
            if same:
                frame["marginColor"]["similarDirections"]=sorted(same)


def order(run, rendered):
    """Stable across retries, independent of the insertion order of direction blocks."""
    import hashlib
    return sorted(rendered.items(),key=lambda item:hashlib.sha256((run+"/"+item[0]).encode()).digest())
