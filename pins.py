"""Pinterest pins + RSS feeds for Picked for Paws.

make_pin(...)  draws a 1000x1500 PNG pin (our own artwork; no Amazon images).
write_feeds()  writes one RSS feed per Pinterest board. Items are released a few per day
               from LAUNCH, so Pinterest auto-publishes a steady drip instead of 150 pins at once.
Pinterest setup: Business account > claim pickedforpaws.com > Settings > Bulk create Pins > Auto-publish,
paste each feed URL and pick its board.
"""
import datetime, html, os, textwrap
from email.utils import format_datetime
from PIL import Image, ImageDraw, ImageFont

W, H = 1000, 1500
INK = (27, 42, 18)
BALL = (212, 239, 60)
CORAL = (229, 72, 43)
WHITE = (255, 255, 255)
CREAM = (251, 253, 244)
CATCOL = {  # (background, icon colour)
    "toys": ((255, 225, 217), (229, 72, 43)), "chews": ((241, 230, 214), (168, 103, 47)),
    "treats": ((255, 241, 199), (168, 116, 0)), "supplements": ((223, 243, 234), (31, 138, 91)),
    "gear": ((227, 233, 255), (59, 85, 201)), "grooming": ((246, 224, 242), (162, 51, 140)),
    "guide": ((212, 239, 60), (27, 42, 18)),
}
HERE = os.path.dirname(os.path.abspath(__file__))

def font(name, size, weight):
    f = ImageFont.truetype(os.path.join(HERE, "fonts", name), size)
    try: f.set_variation_by_name(weight)
    except Exception: pass
    return f

def wrap(d, text, f, width):
    words, lines, cur = text.split(), [], ""
    for w in words:
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= width: cur = t
        else:
            if cur: lines.append(cur)
            cur = w
    if cur: lines.append(cur)
    return lines

def fit_title(d, text, width, max_lines=4):
    for size in (92, 84, 76, 68, 60, 54):
        f = font("Montserrat.ttf", size, "ExtraBold")
        lines = wrap(d, text, f, width)
        if len(lines) <= max_lines: return f, lines, size
    return f, lines[:max_lines], size

def paw(d, cx, cy, s, col):
    d.ellipse([cx - 7*s, cy - 2*s, cx + 7*s, cy + 10*s], fill=col)
    for dx, dy in ((-9, -10), (-3.5, -15), (3.5, -15), (9, -10)):
        d.ellipse([cx + dx*s - 3.3*s, cy + dy*s - 3.3*s, cx + dx*s + 3.3*s, cy + dy*s + 3.3*s], fill=col)

def icon(d, cat, cx, cy, r, col):
    """Big category illustration centred at (cx, cy) inside radius r."""
    if cat == "toys":  # ball with seams
        d.ellipse([cx-r, cy-r, cx+r, cy+r], fill=col)
        layer = Image.new("L", d.im.size, 0); ld = ImageDraw.Draw(layer)
        ld.arc([cx-r*1.7, cy-r*1.9, cx+r*1.7, cy+r*0.25], 0, 180, fill=255, width=int(r*.09))
        ld.arc([cx-r*1.7, cy-r*0.25, cx+r*1.7, cy+r*1.9], 180, 360, fill=255, width=int(r*.09))
        mask = Image.new("L", d.im.size, 0); ImageDraw.Draw(mask).ellipse([cx-r+2, cy-r+2, cx+r-2, cy+r-2], fill=255)
        from PIL import ImageChops
        d._image.paste(WHITE, (0, 0), ImageChops.multiply(layer, mask))
    elif cat == "chews":  # bone
        b = r*.32
        d.rounded_rectangle([cx-r*.75, cy-b*.7, cx+r*.75, cy+b*.7], radius=b*.6, fill=col)
        for ex in (-1, 1):
            for ey in (-1, 1):
                d.ellipse([cx+ex*r*.8-b, cy+ey*b*.75-b, cx+ex*r*.8+b, cy+ey*b*.75+b], fill=col)
    elif cat == "treats":  # star biscuit
        import math
        pts = [(cx + (r if i % 2 == 0 else r*.45)*math.cos(math.pi/2 + i*math.pi/5) * (1),
                cy - (r if i % 2 == 0 else r*.45)*math.sin(math.pi/2 + i*math.pi/5)) for i in range(10)]
        d.polygon(pts, fill=col)
        d.ellipse([cx-r*.12, cy-r*.12, cx+r*.12, cy+r*.12], fill=WHITE)
    elif cat == "supplements":  # capsule
        d.rounded_rectangle([cx-r, cy-r*.42, cx+r, cy+r*.42], radius=r*.42, fill=col)
        d.rounded_rectangle([cx, cy-r*.42, cx+r, cy+r*.42], radius=r*.42, fill=(255, 255, 255))
        d.rectangle([cx, cy-r*.42, cx+r*.4, cy+r*.42], fill=WHITE)
        d.rounded_rectangle([cx-r, cy-r*.42, cx+r, cy+r*.42], radius=r*.42, outline=col, width=int(r*.07))
    elif cat == "gear":  # harness
        d.rounded_rectangle([cx-r*.85, cy-r*.6, cx+r*.85, cy-r*.25], radius=r*.15, fill=col)
        d.polygon([(cx-r*.7, cy-r*.3), (cx+r*.7, cy-r*.3), (cx+r*.45, cy+r*.75), (cx-r*.45, cy+r*.75)], fill=col)
        d.ellipse([cx-r*.18, cy+r*.05, cx+r*.18, cy+r*.41], fill=WHITE)
    elif cat == "grooming":  # brush
        d.rounded_rectangle([cx-r*.9, cy-r*.65, cx+r*.9, cy-r*.15], radius=r*.15, fill=col)
        for i in range(7):
            x = cx - r*.75 + i*(r*1.5/6)
            d.rounded_rectangle([x-r*.05, cy-r*.15, x+r*.05, cy+r*.6], radius=r*.05, fill=col)
    else:  # guide: big paw
        paw(d, cx, cy + 4.15*r/14, r/14, col)

def make_pin(path, title, kicker, lines, cat, footer="Honest picks at pickedforpaws.com", photo=None):
    bg, col = CATCOL.get(cat, CATCOL["guide"])
    im = Image.new("RGB", (W, H), CREAM)
    d = ImageDraw.Draw(im)
    # brand band
    d.rectangle([0, 0, W, 130], fill=BALL)
    paw(d, 90, 70, 2.4, CORAL)
    d.text((140, 66), "Picked for Paws", font=font("Montserrat.ttf", 46, "ExtraBold"), fill=INK, anchor="lm")
    # kicker pill
    kf = font("DMSans.ttf", 34, "Bold")
    kw = d.textlength(kicker, font=kf)
    d.rounded_rectangle([70, 180, 70 + kw + 48, 236], radius=28, fill=INK)
    d.text((94, 208), kicker, font=kf, fill=CREAM, anchor="lm")
    # title
    tf, tl, ts = fit_title(d, title, W - 140)
    y = 270
    for ln in tl:
        d.text((70, y), ln, font=tf, fill=INK)
        y += int(ts * 1.12)
    # picture block
    top = y + 30
    bot = 1150
    if photo and os.path.exists(photo):  # real photo fills the picture box
        ph = Image.open(photo).convert("RGB")
        bw, bh = W - 140, bot - top
        sc = max(bw / ph.width, bh / ph.height)
        ph = ph.resize((int(ph.width * sc) + 1, int(ph.height * sc) + 1))
        lx, ty = (ph.width - bw) // 2, (ph.height - bh) // 2
        ph = ph.crop((lx, ty, lx + bw, ty + bh))
        m = Image.new("L", (bw, bh), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, bw - 1, bh - 1], radius=48, fill=255)
        im.paste(ph, (70, top), m)
    else:
        d.rounded_rectangle([70, top, W - 70, bot], radius=48, fill=bg)
        r = min((bot - top) * .34, 250)
        icon(d, cat, W/2, (top + bot)/2, r, col)
    # supporting lines
    bf = font("DMSans.ttf", 34, "Medium")
    y = bot + 30
    for t in lines[:2]:
        for ln in wrap(d, t, bf, W - 140)[:2]:
            d.text((70, y), ln, font=bf, fill=INK); y += 44
        y += 8
    # footer
    d.rectangle([0, H - 110, W, H], fill=CORAL)
    d.text((W/2, H - 55), footer, font=font("DMSans.ttf", 38, "Bold"), fill=WHITE, anchor="mm")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    im.save(path, optimize=True)

def write_feeds(out, domain, site, feeds, launch, per_day=4, keep=30, today=None):
    """feeds: {feed_slug: (board title, [ {title, desc, link, img} ... ])}. Released per_day items a day from launch."""
    today = today or datetime.date.today()
    E = html.escape
    for slug, (board, items) in feeds.items():
        rel = []
        for i, it in enumerate(items):
            day = launch + datetime.timedelta(days=i // per_day)
            if day <= today:
                when = datetime.datetime.combine(day, datetime.time(14 + (i % per_day) * 2, 0), datetime.timezone.utc)
                rel.append((when, it))
        rel = sorted(rel, key=lambda x: x[0], reverse=True)[:keep]
        body = "".join(f"""<item><title>{E(it['title'])}</title><link>{domain}/{it['link']}</link><guid isPermaLink="true">{domain}/{it['link']}</guid>
<pubDate>{format_datetime(when)}</pubDate><description>{E('<img src="' + domain + '/' + it['img'] + '"/><p>' + it['desc'] + '</p>')}</description>
<enclosure url="{domain}/{it['img']}" type="image/png" length="0"/><media:content url="{domain}/{it['img']}" medium="image" type="image/png" width="1000" height="1500"/></item>
""" for when, it in rel)
        xml = f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:media="http://search.yahoo.com/mrss/" xmlns:atom="http://www.w3.org/2005/Atom"><channel>
<title>{E(site)}: {E(board)}</title><link>{domain}/</link><description>{E(board)} from {E(site)}</description>
<atom:link href="{domain}/feeds/{slug}.xml" rel="self" type="application/rss+xml"/>
{body}</channel></rss>
"""
        os.makedirs(os.path.join(out, "feeds"), exist_ok=True)
        open(os.path.join(out, "feeds", slug + ".xml"), "w").write(xml)
