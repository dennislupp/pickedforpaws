"""Static site generator for Picked for Paws. Run: python3 build.py  -> writes ./site/"""
import html, json, os, re, shutil, urllib.parse, datetime
from data import P, CATS, NEEDS, AISLES, SITE, DOMAIN, TAG, LAUNCH, GOATCOUNTER, NEWSLETTER
import pins
import photos

OUT = "site"
TODAY = datetime.date.today().isoformat()
CSSV = __import__("hashlib").md5(open("style.css", "rb").read()).hexdigest()[:8]  # changes when style.css changes, so browsers never keep an old copy
E = html.escape
AORDER = ["10", "25", "50", "100", "150"]

def slug(s): return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
def amz(q): return "https://www.amazon.com/s?k=" + urllib.parse.quote_plus(q) + "&tag=" + TAG

PRODS = [dict(name=p[0], q=p[1], pet=p[2], cat=p[3], needs=p[4], aisle=p[5], why=p[6], heads=p[7], slug=slug(p[0])) for p in P]
for p in PRODS: p["url"] = "p/" + p["slug"] + ".html"

# ---- live Amazon data (written by fetch_amazon.py). Only used if younger than 23 hours. ----
from zoneinfo import ZoneInfo
LIVE = {}
if os.path.exists("amazon.json"):
    _now = datetime.datetime.now(datetime.timezone.utc)
    for k, d in json.load(open("amazon.json")).items():
        ts = datetime.datetime.fromisoformat(d["fetched_at"])
        if (_now - ts).total_seconds() < 23 * 3600 and d.get("url"):
            ct = ts.astimezone(ZoneInfo("America/Chicago"))
            d["ts_ms"] = int(ts.timestamp() * 1000)
            d["asof"] = ct.strftime("%b %-d, %-I:%M %p CT")
            LIVE[k] = d
for p in PRODS:
    d = LIVE.get(p["slug"])
    p["live"] = d
    p["buy"] = d["url"] if d else None
    if d and d.get("price"):  # the real price decides the aisle
        x = d["price"]
        p["aisle"] = "10" if x < 10 else "25" if x < 25 else "50" if x < 50 else "100" if x < 100 else "150"

# exact product pages: asins.json maps product slug -> Amazon ASIN (hand-checked; fetch_amazon.py reuses it)
ASINS = json.load(open("asins.json")) if os.path.exists("asins.json") else {}
def amz_dp(asin): return f"https://www.amazon.com/dp/{asin}?tag={TAG}"
def buy_url(p):
    if p["buy"]: return p["buy"]
    if ASINS.get(p["slug"]): return amz_dp(ASINS[p["slug"]])
    return amz(p["q"])

def live_block(p, r, big=False):
    d = p["live"]
    if not d or not d.get("price_disp"): return ""
    lst = f'<span class="was">List: <s>{E(d["list_disp"])}</s></span>' if d.get("list_disp") else ""
    return (f'<div class="live" data-ts="{d["ts_ms"]}"><div class="price{" big" if big else ""}">{E(d["price_disp"])}{lst}</div>'
            f'<div class="asof">Amazon.com price as of {E(d["asof"])} · <a href="{r}about.html#prices">Details</a></div></div>')

def live_img(p):
    d = p["live"]
    if not d or not d.get("img"): return ""
    badge = f'<span class="off">-{d["pct"]}%</span>' if d.get("pct") and d["pct"] >= 5 else ""
    return f'<div class="live pic" data-ts="{d["ts_ms"]}">{badge}<img src="{E(d["img"])}" alt="{E(p["name"])}" loading="lazy"></div>'


def for_pet(p, pet): return p["pet"] == pet or p["pet"] == "both"
def in_aisle(p, a):  # cumulative "under" aisles; $100+ is its own band
    return p["aisle"] == "150" if a == "150" else (p["aisle"] != "150" and AORDER.index(p["aisle"]) <= AORDER.index(a))
PETW = {"dog": ("Dog", "Dogs", "dog"), "cat": ("Cat", "Cats", "cat")}

# ---------------- copy ----------------
CAT_INTRO = {
 ("dog","toys"): "The right dog toy depends less on price than on how your dog plays. Chewers need dense rubber, fetch dogs need a ball that bounces and floats, and smart, busy dogs need puzzles that make them work for food.",
 ("dog","chews"): "Chewing is normal, calming and good for dogs. The goal is to give them something legal to chew that lasts, without being so hard it risks a cracked tooth.",
 ("dog","treats"): "Treats do two jobs: everyday rewards and high-value training. Keep a small, soft, low-calorie option for training and something special for the hard moments.",
 ("dog","supplements"): "Joint, probiotic, fish oil and calming products are the common ones. They can help some dogs, but they aren't medicine. Bring the label to your vet before you start one.",
 ("dog","gear"): "Harnesses, beds, crates and car gear that make daily life with a dog easier. Measure first; fit matters more than brand.",
 ("dog","grooming"): "Brushing, nails, teeth and baths. A few good tools at home save money at the groomer and catch problems early.",
 ("cat","toys"): "Cats need to hunt every day, especially indoors. Wand toys you move like prey beat a basket of toys they ignore, and a few solo toys cover the hours you're away.",
 ("cat","chews"): "Most cats aren't big chewers, but lick mats are a handy calming tool for vet visits, nail trims and stressful days.",
 ("cat","treats"): "Treats are training tools for cats too: carrier practice, pill time and building trust. Keep portions small for indoor cats.",
 ("cat","supplements"): "Probiotics, joint support and hairball remedies are the common cat supplements. Cats hide illness well, so check with your vet before you treat a symptom yourself.",
 ("cat","gear"): "Fountains, scratchers, perches, trees and carriers. Indoor cats need vertical space, a place to scratch and a view.",
 ("cat","grooming"): "Nail trims, brushing and dental care. Start young and go slow, a couple of minutes at a time, with treats.",
}
NEED_INTRO = {
 "young": "Young pets need soft-mouthed toys for baby teeth, small training treats, gear that fits now and gentle grooming started early. Here's what we'd buy first.",
 "senior": "Older pets slow down, but they still need daily play and brain work. Think softer beds, joint support to discuss with your vet, gentler grooming and easy puzzles.",
 "chewer": "Power chewers need dense rubber and nylon, sized up, and checked weekly. Plush and rope are for supervised play only.",
 "bored": "Boredom causes most chewing, digging and night-time chaos. Puzzles, food toys and sniffing games give a busy brain a job.",
 "anxious": "Anxiety shows up as pacing, hiding, chewing and accidents. Calming tools and lick mats can take the edge off; serious or sudden anxiety is a vet conversation.",
 "indoor": "Indoor cats need to hunt, climb, scratch and look outside. These picks cover all four without much space.",
 "active": "High-energy pets need a real outlet every day. These picks help you burn more energy in less time, safely.",
}
GUIDES = [
 ("toys-for-power-chewers", "Toys for power chewers that actually last", "dog",
  "If your dog shreds plush in minutes, the fix is material, not price.",
  [("Pick dense rubber or nylon", "Solid natural rubber (like the black KONG Extreme) and dense nylon hold up best. Rope and plush are for supervised play only."),
   ("Size up", "A toy your dog can fit fully behind its back teeth is a choking risk. When in doubt, go one size bigger."),
   ("Check toys weekly", "Retire anything with chunks missing, cracks or sharp edges."),
   ("Make it last longer", "Stuff a rubber toy with kibble and wet food and freeze it. A 2-minute toy becomes a 30-minute one."),
   ("Rotate", "Keep two or three toys out and swap them every few days so each stays interesting.")],
  ["kong-extreme","goughnuts-ring","benebone-wishbone","west-paw-toppl","petstages-dogwood-stick","himalayan-yak-chews"]),
 ("pet-supplements-ask-your-vet", "Pet supplements: what to ask your vet first", "both",
  "Joint, probiotic, fish oil and calming products can help some pets. They are not medicine, and a label can't tell you what your pet needs.",
  [("Bring the label", "Take the bottle or a photo of the label to your next visit."),
   ("Ask about interactions", "Some supplements interact with medications or conditions. Your vet knows your pet's history."),
   ("One at a time", "Start one new product at a time so you can tell what's working."),
   ("Give it a fair trial", "Joint products often take several weeks before you'd notice a difference."),
   ("Know when it's not a supplement problem", "Sudden limping, ongoing diarrhea, vomiting or a big change in behavior needs a vet, not a sprinkle.")],
  ["purina-fortiflora-dog","nutramax-cosequin-ds","nordic-naturals-omega-3-pet","purina-fortiflora-cat","nutramax-cosequin-for-cats","vetriscience-composure"]),
 ("indoor-cat-enrichment", "Keeping an indoor cat busy", "cat",
  "Indoor cats need to hunt something every day. Two short wand sessions beat a basket of ignored toys.",
  [("Move the toy like prey", "Away from the cat, behind furniture, with pauses. Never wave it in their face."),
   ("Finish the hunt", "End each session with a catch and a treat so the hunt feels complete."),
   ("Put strings away", "Wand toys go in a drawer after play. Swallowed string is an emergency."),
   ("Go vertical", "A cat tree and a window perch give your cat territory without more floor space."),
   ("Make meals a hunt", "Treat puzzles and hunting feeders turn food into a game while you're out.")],
  ["da-bird-wand-toy","cat-dancer","cat-window-perch","go-pet-club-cat-tree","doc-phoebe-indoor-hunting-feeder","catit-senses-2-0-digger"]),
 ("new-puppy-checklist", "New puppy checklist: only what you need", "dog",
  "You need far less than the internet says. Start here and add as you learn your puppy.",
  [("One chew and one comfort toy", "A puppy-rubber chew for teething and a soft toy for naps."),
   ("Small, soft training treats", "You'll hand out dozens a day, so tiny and low-calorie matters."),
   ("A harness that fits now", "Not one to grow into. You'll replace it once or twice."),
   ("A crate with a divider", "Buy the adult size and block it off while your puppy is small."),
   ("Enzyme cleaner", "Accidents will happen. Enzyme cleaners remove the smell so they don't return to the spot."),
   ("Your vet's number", "Save it in your phone today, plus the nearest emergency clinic.")],
  ["kong-puppy","zuke-s-mini-naturals","petsafe-easy-walk-harness","midwest-icrate","nature-s-miracle-stain-and-odor","hertzko-slicker-brush"]),
 ("calming-an-anxious-dog", "Fireworks and storms: a calm-down kit for anxious dogs", "dog",
  "Noise anxiety is common. A plan made before the noise starts works far better than scrambling during it.",
  [("Make a safe spot", "A crate or corner with a blanket over it, away from windows."),
   ("Give them something to lick", "A frozen lick mat or stuffed KONG gives them a calming job."),
   ("Try pressure", "A snug wrap like a ThunderShirt helps some dogs. Put it on during calm times first."),
   ("Talk to your vet early", "For severe fear, ask your vet weeks ahead. There are good options."),
   ("Check in from away", "A pet camera shows you how your dog really does when you're out.")],
  ["lickimat-classic","thundershirt","vetriscience-composure","kong-classic","furbo-dog-camera","snuffle-mat"]),
 ("senior-dog-comfort", "Making life easier for a senior dog", "dog",
  "Older dogs still want to play and sniff. Small changes at home keep them comfortable and engaged.",
  [("Upgrade the bed", "Thick foam with a bolster is easier on hips and elbows than a flat cushion."),
   ("Ask about joint support", "Your vet can tell you whether a joint supplement makes sense."),
   ("Keep the brain busy", "Easy puzzles and snuffle mats give mental exercise without hard physical work."),
   ("Don't skip teeth", "Dental disease is common in older dogs. Brushing and checkups matter more with age."),
   ("Watch for changes", "Stiffness, drinking more, or confusion are worth mentioning at the next visit.")],
  ["furhaven-orthopedic-dog-bed","big-barker-orthopedic-bed","nutramax-cosequin-ds","snuffle-mat","virbac-c-e-t-enzymatic-toothpaste","nina-ottosson-dog-brick"]),
 ("holiday-gifts-for-dogs", "Holiday gifts for dogs they'll actually use", "dog",
  "Skip the novelty plush that's in pieces by noon. These are the gifts dogs keep coming back to, from stocking stuffers to the big one.",
  [("Get the size right", "Most toys come in sizes. Pick by your dog's weight and jaw, and go one size up for big chewers. A toy that fits behind the back teeth is a choking risk."),
   ("Match the gift to the dog", "Chewers want dense rubber or nylon. Thinkers want a puzzle. Fetch fans want a better ball. Couch dogs want a better bed."),
   ("Treats in moderation", "A holiday bag of treats is a great stocking stuffer. Keep extras to about a tenth of daily calories, and keep people food like chocolate, grapes and xylitol out of reach."),
   ("Stocking stuffers under $15", "A KONG, a Chuckit ball, a lick mat or a bag of single-ingredient treats all land well and don't break the budget."),
   ("Gifts for the dog's person", "A pet camera, a GPS tracker or a no-pull harness makes life easier for the human too."),
   ("Order early", "Check the delivery date on Amazon before you buy so it arrives in time.")],
  ["kong-classic","chuckit-ultra-ball","lickimat-classic","stewart-freeze-dried-liver","outward-hound-hide-a-squirrel","nina-ottosson-dog-tornado","benebone-wishbone","multipet-lamb-chop","zippypaws-skinny-peltz","ruffwear-front-range-harness","furbo-dog-camera","big-barker-orthopedic-bed"]),
 ("holiday-gifts-for-cats", "Holiday gifts for cats (that beat the box they came in)", "cat",
  "Cats are hard to shop for. These are the toys, treats and comfort upgrades that most cats actually use.",
  [("Pick toys that move like prey", "Wand toys and hidden-motion toys tap into hunting. Most cats ignore toys that just sit there."),
   ("Catnip isn't for every cat", "About a third of cats don't react to it. If yours doesn't, choose a wand or track toy instead."),
   ("Give them somewhere to be", "A scratcher lounge, a window perch or a cat tree is a gift they'll use every day."),
   ("Treats as stocking stuffers", "Lickable treats and single-ingredient freeze-dried bites are easy wins. Go easy on portions."),
   ("Safety with strings and ribbon", "Put wand toys away after play and keep gift ribbon off the floor. Swallowed string is an emergency."),
   ("Order early", "Check the delivery date on Amazon before you buy so it arrives in time.")],
  ["da-bird-wand-toy","yeowww-catnip-banana","kong-kickeroo","inaba-churu","purebites-freeze-dried-chicken","petstages-tower-of-tracks","bergan-turbo-scratcher","smartykat-hot-pursuit","petfusion-scratcher-lounge","catit-flower-fountain","cat-window-perch","doc-phoebe-indoor-hunting-feeder"]),
]
HOLIDAY_ON = datetime.date.today() <= datetime.date(datetime.date.today().year, 12, 25) and datetime.date.today().month >= 11
HOLIDAY_GUIDES = {"dog": "g/holiday-gifts-for-dogs.html", "cat": "g/holiday-gifts-for-cats.html"}

ICON = {
 "toys": ('#ffe1d9', '#e5482b', '<circle cx="16" cy="16" r="11" fill="currentColor"/><path d="M6 12 Q16 18 26 12 M6 20 Q16 14 26 20" stroke="#fff" stroke-width="2" fill="none"/>'),
 "chews": ('#f1e6d6', '#a8672f', '<path d="M7 11a4 4 0 1 1 5-4l8 8a4 4 0 1 1 4 5 4 4 0 1 1-5 4l-8-8a4 4 0 1 1-4-5z" fill="currentColor"/>'),
 "treats": ('#fff1c7', '#a87400', '<path d="M16 5l3.2 6.6 7.3 1-5.3 5.1 1.3 7.2L16 21.5 9.5 24.9l1.3-7.2L5.5 12.6l7.3-1z" fill="currentColor"/>'),
 "supplements": ('#dff3ea', '#1f8a5b', '<rect x="6" y="11" width="20" height="10" rx="5" fill="currentColor"/><rect x="16" y="11" width="10" height="10" rx="5" fill="#fff" opacity=".55"/>'),
 "gear": ('#e3e9ff', '#3b55c9', '<path d="M6 10h20v4l-4 2v8h-12v-8l-4-2z" fill="currentColor"/><circle cx="16" cy="18" r="2.2" fill="#fff"/>'),
 "grooming": ('#f6e0f2', '#a2338c', '<rect x="5" y="7" width="22" height="8" rx="3" fill="currentColor"/><path d="M8 15v9M12 15v9M16 15v9M20 15v9M24 15v9" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/>'),
}
LOGO = '<svg viewBox="0 0 32 32" aria-hidden="true"><circle cx="16" cy="20" r="7" fill="#e5482b"/><circle cx="8" cy="11" r="3.4" fill="#e5482b"/><circle cx="14" cy="6.5" r="3.4" fill="#e5482b"/><circle cx="20.5" cy="7" r="3.4" fill="#e5482b"/><circle cx="25.5" cy="12" r="3.4" fill="#e5482b"/></svg>'
PETS_SVG = open("pets.svg").read()

PAGES = []  # (path) for sitemap
PH = photos.fetch(OUT)

def pin_path(path): return "pins/" + slug(path.replace(".html", "")) + ".png"

def who(p): return {"both": "Dogs and cats", "dog": "Dogs", "cat": "Cats"}[p["pet"]]

def card(p, r):
    bg, fg, svg = ICON[p["cat"]]
    tags = "".join(f'<span class="tag">{E(NEEDS[n][0])}</span>' for n in p["needs"])
    return f'''<article class="card">{live_img(p)}
<div class="top"><div class="ic" style="background:{bg};color:{fg}"><svg viewBox="0 0 32 32" aria-hidden="true">{svg}</svg></div><div><h3><a href="{r}{p["url"]}">{E(p["name"])}</a></h3><div class="meta">{who(p)} · {CATS[p["cat"]]}{"" if p["live"] else " · " + AISLES[p["aisle"]][0] + " (typical)"}</div></div></div>
<p>{E(p["why"])}</p>
{f'<div class="tags">{tags}</div>' if tags else ''}
<div class="warn"><strong>Heads-up:</strong> {E(p["heads"])}</div>
{live_block(p, r)}<a class="buy" href="{E(buy_url(p))}" target="_blank" rel="sponsored nofollow noopener">See today's price on Amazon</a>
</article>'''

def shelf(items, r): return '<div class="shelf">' + "".join(card(p, r) for p in items) + "</div>"

ANALYTICS = f'<script data-goatcounter="https://{GOATCOUNTER}.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>' if GOATCOUNTER else ""
# counts clicks on Amazon buttons as events like "amazon/kong-classic" (no personal data)
CLICKS = """<script>document.addEventListener("click",e=>{const a=e.target.closest("a.buy");if(!a||!window.goatcounter||!goatcounter.count)return;const h=a.closest("article,section");const t=h&&h.querySelector("h1,h3");goatcounter.count({path:"amazon"+location.pathname.replace(/\\.html$/,""),title:"Amazon click: "+(t?t.textContent.trim():location.pathname),event:true})})</script>""" if GOATCOUNTER else ""
SIGNUP = f'''<section class="band signup" id="signup"><div class="wrap"><div><h2>Get the good picks by email</h2><p>One short email when we add something worth buying or a deal is actually good. No spam, unsubscribe anytime.</p></div>
<form action="https://buttondown.com/api/emails/embed-subscribe/{NEWSLETTER}" method="post" target="_blank"><label for="nl-email" class="sr">Email address</label><input id="nl-email" type="email" name="email" placeholder="you@example.com" required autocomplete="email"><input type="hidden" name="tag" value="site"><button type="submit">Subscribe</button></form>
<p class="fine">By subscribing you agree to get emails from us. See our <a href="{{R}}privacy.html">privacy policy</a>.</p></div></section>''' if NEWSLETTER else ""

def page(path, title, desc, body, crumbs=None, head_extra=""):
    depth = path.count("/")
    r = "../" * depth
    canon = DOMAIN + "/" + ("" if path == "index.html" else path)
    ld = ""
    if crumbs:
        items = [{"@type": "ListItem", "position": i + 1, "name": n, "item": DOMAIN + "/" + (u if u != "index.html" else "")} for i, (n, u) in enumerate(crumbs)]
        ld = '<script type="application/ld+json">' + json.dumps({"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": items}) + "</script>"
    doc = f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(title)}</title>
<meta name="description" content="{E(desc)}">
<link rel="canonical" href="{canon}">
<meta name="p:domain_verify" content="bf4309b3ad190ec47ce02514047a92e6"/>
<meta property="og:image" content="{DOMAIN}/{pin_path(path)}"><meta name="twitter:card" content="summary_large_image">
<meta property="og:title" content="{E(title)}"><meta property="og:description" content="{E(desc)}"><meta property="og:type" content="website"><meta property="og:url" content="{canon}">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Fredoka:wght@500;600;700&family=Nunito+Sans:opsz,wght@6..12,400;6..12,600;6..12,800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="{r}style.css?v={CSSV}">
{ld}{head_extra}{ANALYTICS}
</head>
<body>
<div class="disc-top">We may earn a commission when you buy through our links, at no extra cost to you. <a href="{r}about.html">How this works</a></div>
<header class="nav"><div class="wrap">
<a class="logo" href="{r}index.html">{LOGO}{SITE}</a>
<nav><a href="{r}dogs.html">Dogs</a><a href="{r}cats.html">Cats</a><a href="{r}index.html#aisles">Price aisles</a><a href="{r}guides.html">Guides</a><a href="{r}about.html">About</a></nav>
</div></header>
{body.replace("{R}", r)}
{SIGNUP.replace("{R}", r)}<footer class="band" style="padding-block:24px"><div class="wrap">
<span><strong>{SITE}</strong>. Honest picks for dogs and cats. <a href="{r}about.html">About and disclosure</a> · <a href="{r}privacy.html">Privacy</a></span>
<span>As an Amazon Associate I earn from qualifying purchases.</span>
</div></footer>
<script>{{const n=Date.now();for(const e of document.querySelectorAll(".live[data-ts]"))if(n-+e.dataset.ts>864e5)e.remove()}}</script>{CLICKS}
</body>
</html>
'''
    fp = os.path.join(OUT, path)
    os.makedirs(os.path.dirname(fp) or OUT, exist_ok=True)
    open(fp, "w").write(doc)
    PAGES.append(path)

def crumbs_html(c):
    return '<div class="crumbs">' + " › ".join(f'<a href="{{R}}{u}">{E(n)}</a>' for n, u in c[:-1]) + f" › {E(c[-1][0])}</div>"

def header(c, h1, lead):
    fig = photos.figure(c[-1][1], PH, "{R}")
    if fig:
        return f'<section class="band phead"><div class="wrap phgrid"><div>{crumbs_html(c)}<h1>{E(h1)}</h1><p>{E(lead)}</p></div>{fig}</div></section>'
    return f'<section class="band phead"><div class="wrap">{crumbs_html(c)}<h1>{E(h1)}</h1><p>{E(lead)}</p></div></section>'

def related_links(links):
    if not links: return ""
    return '<section class="band dark"><div class="wrap"><h2>Keep browsing</h2><div class="tiles">' + "".join(f'<a class="tile" href="{{R}}{u}">{E(t)}<small>{E(s)}</small></a>' for t, u, s in links) + "</div></div></section>"

NOTE = '<p class="note" style="margin-top:18px">Price aisles are typical prices and can change. Tap through for today\'s price.</p>'

# ---------------- generated page sets ----------------
cat_pages, need_pages, aisle_pages, combo_pages = {}, {}, {}, {}
for pet in ("dog", "cat"):
    for c in CATS:
        items = [p for p in PRODS if for_pet(p, pet) and p["cat"] == c]
        if len(items) >= 2: cat_pages[(pet, c)] = (f"{pet}-{c}.html", items)
    for n in NEEDS:
        items = [p for p in PRODS if for_pet(p, pet) and n in p["needs"]]
        if len(items) >= 4: need_pages[(pet, n)] = (f"{slug(NEEDS[n][1 if pet == 'dog' else 2])}.html", items)
    for a in AORDER:
        items = [p for p in PRODS if for_pet(p, pet) and in_aisle(p, a)]
        if len(items) >= 4: aisle_pages[(pet, a)] = (f"{pet}-gifts-{AISLES[a][1]}.html", items)
        for c in CATS:
            items = [p for p in PRODS if for_pet(p, pet) and p["cat"] == c and in_aisle(p, a)]
            full = cat_pages.get((pet, c), (None, []))[1]
            if len(items) >= 3 and len(items) < len(full):  # skip pages identical to the category page
                combo_pages[(pet, c, a)] = (f"{pet}-{c}-{AISLES[a][1]}.html", items)

def cat_title(pet, c): return f"{PETW[pet][0]} {CATS[c].lower()}"

# category pages
for (pet, c), (path, items) in cat_pages.items():
    T = cat_title(pet, c)
    links = [(f"{T} {AISLES[a][0].lower()}", combo_pages[(pet, c, a)][0], f"{len(combo_pages[(pet, c, a)][1])} picks") for a in AORDER if (pet, c, a) in combo_pages]
    links += [(cat_title(pet, c2), p2, f"{len(i2)} picks") for (pt, c2), (p2, i2) in cat_pages.items() if pt == pet and c2 != c]
    page(path, f"Best {T.lower()}: {len(items)} honest picks | {SITE}",
         f"{len(items)} hand-picked {T.lower()} with notes on who each suits and when to skip it.",
         header([("Home", "index.html"), (PETW[pet][1], f"{pet}s.html"), (T, path)], f"The best {T.lower()}, picked by need", CAT_INTRO[(pet, c)])
         + f'<section class="band"><div class="wrap">{shelf(items, "{R}")}{NOTE}</div></section>' + related_links(links),
         [("Home", "index.html"), (PETW[pet][1], f"{pet}s.html"), (T, path)])

# combo pages (pet x category x budget)
for (pet, c, a), (path, items) in combo_pages.items():
    T = cat_title(pet, c); A = AISLES[a][0]
    lead = f"{len(items)} {T.lower()} that typically cost {A.lower()}. " + CAT_INTRO[(pet, c)].split(". ")[0] + "."
    links = [(f"All {T.lower()}", cat_pages[(pet, c)][0], f"{len(cat_pages[(pet, c)][1])} picks")]
    links += [(f"{T} {AISLES[b][0].lower()}", combo_pages[(pet, c, b)][0], f"{len(combo_pages[(pet, c, b)][1])} picks") for b in AORDER if b != a and (pet, c, b) in combo_pages]
    if (pet, a) in aisle_pages: links.append((f"Everything for {PETW[pet][1].lower()} {A.lower()}", aisle_pages[(pet, a)][0], "All categories"))
    page(path, f"{T} {A.lower()}: {len(items)} picks | {SITE}",
         f"The best {T.lower()} {A.lower()}, hand-picked with honest notes on who each one suits.",
         header([("Home", "index.html"), (PETW[pet][1], f"{pet}s.html"), (T, cat_pages[(pet, c)][0]), (A, path)], f"{T} {A.lower()}", lead)
         + f'<section class="band"><div class="wrap">{shelf(items, "{R}")}{NOTE}</div></section>' + related_links(links),
         [("Home", "index.html"), (T, cat_pages[(pet, c)][0]), (A, path)])

# need pages
for (pet, n), (path, items) in need_pages.items():
    label = NEEDS[n][1 if pet == "dog" else 2]
    T = f"Best products for {label}"
    links = [(f"For {NEEDS[m][1 if pet == 'dog' else 2]}", p2, f"{len(i2)} picks") for (pt, m), (p2, i2) in need_pages.items() if pt == pet and m != n]
    page(path, f"{T}: {len(items)} picks | {SITE}",
         f"Toys, treats, supplements and gear for {label}, hand-picked with honest notes.",
         header([("Home", "index.html"), (PETW[pet][1], f"{pet}s.html"), (T, path)], T[0].upper() + T[1:], NEED_INTRO[n])
         + f'<section class="band"><div class="wrap">{shelf(items, "{R}")}{NOTE}</div></section>' + related_links(links),
         [("Home", "index.html"), (PETW[pet][1], f"{pet}s.html"), (T, path)])

# aisle pages (pet x budget)
for (pet, a), (path, items) in aisle_pages.items():
    A = AISLES[a][0]
    T = f"{PETW[pet][0]} gifts {A.lower()}"
    links = [(f"{PETW[pet][0]} gifts {AISLES[b][0].lower()}", aisle_pages[(pet, b)][0], f"{len(aisle_pages[(pet, b)][1])} picks") for b in AORDER if b != a and (pet, b) in aisle_pages]
    page(path, f"{T}: {len(items)} picks | {SITE}",
         f"{len(items)} gifts and essentials for {PETW[pet][1].lower()} that typically cost {A.lower()}.",
         header([("Home", "index.html"), (PETW[pet][1], f"{pet}s.html"), (A, path)], T, f"Toys, treats, gear and more for {PETW[pet][1].lower()} that typically cost {A.lower()}. Sorted by category.")
         + f'<section class="band"><div class="wrap">{shelf(sorted(items, key=lambda p: list(CATS).index(p["cat"])), "{R}")}{NOTE}</div></section>' + related_links(links),
         [("Home", "index.html"), (A, path)])

# pet hub pages
for pet in ("dog", "cat"):
    W = PETW[pet]
    items = [p for p in PRODS if for_pet(p, pet)]
    tiles = lambda d: "".join(f'<a class="tile" href="{{R}}{v[0]}">{E(t)}<small>{len(v[1])} picks</small></a>' for t, v in d)
    body = header([("Home", "index.html"), (W[1], f"{pet}s.html")], f"Everything we'd buy for {W[1].lower()}", f"{len(items)} hand-picked products. Browse by category, by what's going on with your {pet}, or by budget.")
    body += '<section class="band"><div class="wrap"><h2>By category</h2><div class="tiles">' + tiles([(cat_title(pet, c), v) for (pt, c), v in cat_pages.items() if pt == pet]) + "</div>"
    body += '<h2 style="margin-top:28px">By situation</h2><div class="tiles">' + tiles([(f"For {NEEDS[n][1 if pet == 'dog' else 2]}", v) for (pt, n), v in need_pages.items() if pt == pet]) + "</div>"
    body += '<h2 style="margin-top:28px">By budget</h2><div class="tiles">' + tiles([(f"{AISLES[a][0]}", v) for (pt, a), v in aisle_pages.items() if pt == pet]) + "</div></div></section>"
    page(f"{pet}s.html", f"Best {W[1].lower()} products: toys, treats, supplements, gear | {SITE}",
         f"Hand-picked toys, chews, treats, supplements and gear for {W[1].lower()}, by need and budget.", body,
         [("Home", "index.html"), (W[1], f"{pet}s.html")])

# product pages
BYSLUG = {p["slug"]: p for p in PRODS}
for p in PRODS:
    pets = ["dog", "cat"] if p["pet"] == "both" else [p["pet"]]
    pet0 = pets[0]
    rel = [q for q in PRODS if q is not p and q["cat"] == p["cat"] and (q["pet"] == p["pet"] or q["pet"] == "both" or p["pet"] == "both")][:6]
    links = [(cat_title(pt, p["cat"]), cat_pages[(pt, p["cat"])][0], "See all") for pt in pets if (pt, p["cat"]) in cat_pages]
    links += [(f"For {NEEDS[n][1 if pt == 'dog' else 2]}", need_pages[(pt, n)][0], "See all") for pt in pets for n in p["needs"] if (pt, n) in need_pages]
    bg, fg, svg = ICON[p["cat"]]
    good = ", ".join(NEEDS[n][0].lower() for n in p["needs"]) or "most pets"
    body = f'''<section class="band phead"><div class="wrap">{crumbs_html([("Home","index.html"),(PETW[pet0][1], f"{pet0}s.html"),(cat_title(pet0,p["cat"]), cat_pages[(pet0,p["cat"])][0]),(p["name"], p["url"])])}
<h1>{E(p["name"])}: our honest take</h1></div></section>
<section class="band"><div class="wrap prod">
<div class="article"><h2>Why we picked it</h2><p>{E(p["why"])}</p><h2 style="margin-top:22px">Before you buy</h2><p>{E(p["heads"])}</p>
{'<p>Supplements are not medicine. Check with your vet before starting one, especially if your pet takes medication or has a health condition.</p>' if p["cat"] == "supplements" else ''}</div>
<aside class="box">{live_img(p)}<div class="ic" style="background:{bg};color:{fg}"><svg viewBox="0 0 32 32" aria-hidden="true">{svg}</svg></div>
<dl><dt>For</dt><dd>{who(p)}</dd><dt>Category</dt><dd>{CATS[p["cat"]]}</dd><dt>Good if</dt><dd>{E(good)}</dd>{"" if p["live"] else "<dt>Price</dt><dd>Typically " + AISLES[p["aisle"]][0].lower() + "</dd>"}</dl>
{live_block(p, "{R}", True)}<a class="buy" href="{E(buy_url(p))}" target="_blank" rel="sponsored nofollow noopener">See today's price on Amazon</a>
<p class="note" style="margin:0">We earn a commission if you buy, at no cost to you.</p></aside>
</div></section>
<section class="band" style="padding-top:0"><div class="wrap"><h2>Similar picks</h2>{shelf(rel, "{R}")}</div></section>''' + related_links(links)
    page(p["url"], f"{p['name']} review: who it's for and when to skip it | {SITE}",
         f"Our honest take on the {p['name']}: {p['why'][:110]}", body,
         [("Home", "index.html"), (cat_title(pet0, p["cat"]), cat_pages[(pet0, p["cat"])][0]), (p["name"], p["url"])])

# guides
for gslug, title, pet, lead, steps, picks in GUIDES:
    items = [BYSLUG[s] for s in picks]
    body = header([("Home", "index.html"), ("Guides", "guides.html"), (title, f"g/{gslug}.html")], title, lead)
    body += '<section class="band"><div class="wrap article">' + "".join(f"<h2>{i+1}. {E(h)}</h2><p>{E(t)}</p>" for i, (h, t) in enumerate(steps)) + "</div></section>"
    body += f'<section class="band" style="padding-top:0"><div class="wrap"><h2>Picks from this guide</h2>{shelf(items, "{R}")}</div></section>'
    body += related_links([(g[1], f"g/{g[0]}.html", "Guide") for g in GUIDES if g[0] != gslug][:4])
    page(f"g/{gslug}.html", f"{title} | {SITE}", lead, body, [("Home", "index.html"), ("Guides", "guides.html"), (title, f"g/{gslug}.html")])

page("guides.html", f"Pet buying guides | {SITE}", "Short, practical guides to choosing toys, supplements and gear for dogs and cats.",
     header([("Home", "index.html"), ("Guides", "guides.html")], "Guides before you buy", "Short, practical reads. The shelves tell you what; these tell you how to choose.")
     + '<section class="band"><div class="wrap"><div class="tiles">' + "".join(f'<a class="tile" href="{{R}}g/{g[0]}.html">{E(g[1])}<small>{E(g[3])}</small></a>' for g in GUIDES) + "</div></div></section>")

page("about.html", f"About and disclosure | {SITE}", f"How {SITE} picks products and how the site makes money.",
     header([("Home", "index.html"), ("About", "about.html")], "How we pick, and how we make money", "Straight answers.")
     + f'''<section class="band"><div class="wrap article">
<h2>How we pick</h2><p>Every product earns its spot for a reason we can explain in a sentence: who it's for, what problem it solves, and when you'd be better off with something else. We favor long-standing products with a strong reputation among owners, trainers and vets, and we say plainly when something isn't for every pet.</p>
<h2 id="prices">Prices</h2><p>Where we show a price, it comes from Amazon and is refreshed automatically. Product prices and availability are accurate as of the date and time shown and are subject to change. Any price and availability information displayed on Amazon at the time of purchase will apply to the purchase of the product.</p><p>Where we show only a price aisle, it's a typical price. Tap through for today's price.</p>
<h2>How this site makes money</h2><p>Links on {SITE} go to Amazon. If you buy something after clicking, we earn a small commission. It costs you nothing extra and doesn't change which products we recommend.</p>
<p><strong>As an Amazon Associate I earn from qualifying purchases.</strong></p>
<h2>Not veterinary advice</h2><p>Nothing on this site is veterinary advice. Check with your vet before starting a supplement, and call them if something seems off with your pet.</p>
<p class="note">Pet photos courtesy of the photographers of Unsplash.</p>
</div></section>''')

page("privacy.html", f"Privacy | {SITE}", f"{SITE} privacy policy.",
     header([("Home", "index.html"), ("Privacy", "privacy.html")], "Privacy", f"Last updated {TODAY}.")
     + f'''<section class="band"><div class="wrap article">
<p>{SITE} does not ask you to create an account or collect your name or payment details.</p>
<p>We use GoatCounter, a privacy-friendly analytics service, to count page views and clicks on our Amazon buttons. It does not use cookies or collect personal information, and we can't identify you from it. The finder on the home page remembers your last filters in your own browser only.</p>
<p>If you sign up for our email list, your email address is stored by our email provider, Buttondown, and used only to send you our emails. Every email has an unsubscribe link.</p>
<p>When you click a link to Amazon, Amazon may set cookies to credit us for a sale. Amazon's own privacy notice covers what they collect.</p>
</div></section>''')

page("404.html", f"Page not found | {SITE}", "Page not found.",
     header([("Home", "index.html"), ("Not found", "404.html")], "That page wandered off", "Try the finder on the home page, or browse dogs or cats."))
PAGES.remove("404.html")

# ---------------- home ----------------
HOLIDAY_HTML = (f'''<section class="band holiday"><div class="wrap"><h2>Holiday gift guides</h2><div class="tiles">
<a class="tile" href="{HOLIDAY_GUIDES['dog']}">Gifts for dogs<small>Stocking stuffers to the big one</small></a>
<a class="tile" href="{HOLIDAY_GUIDES['cat']}">Gifts for cats<small>Toys and comfort they'll actually use</small></a>
<a class="tile" href="{aisle_pages[("dog","25")][0]}">Dog gifts under $25<small>{len(aisle_pages[("dog","25")][1])} picks</small></a>
<a class="tile" href="{aisle_pages[("cat","25")][0]}">Cat gifts under $25<small>{len(aisle_pages[("cat","25")][1])} picks</small></a>
</div></div></section>''') if HOLIDAY_ON else ""
finder_data = [[p["name"], p["pet"], p["cat"], p["needs"], p["aisle"], p["why"], p["heads"], buy_url(p), p["url"],
                [p["live"].get("img"), p["live"].get("price_disp"), p["live"].get("list_disp"), p["live"].get("pct"), p["live"]["ts_ms"], p["live"]["asof"]] if p["live"] else None] for p in PRODS]
home = f'''<section class="band hero"><div class="wrap">
<div style="padding-bottom:clamp(24px,4vw,48px)"><h1>The right toy, chew or supplement for your pet, picked in 30 seconds</h1>
<p>Tell us who you're shopping for and what's going on. We'll show what we'd hand a friend, with a straight note on who each pick suits and when to skip it.</p></div>
{photos.figure('index.html', PH, '') or PETS_SVG}
</div></section>
{HOLIDAY_HTML}<section class="band" id="finder" style="padding-bottom:16px"><div class="wrap">
<h2>Pet finder</h2>
<div class="ctrl"><span>Shopping for</span><div class="chips" id="pet"></div><span>Looking for</span><div class="chips" id="cat"></div><span>Budget</span><div class="chips" id="bud"></div><span>Good if your pet is</span><div class="chips" id="sit"></div></div>
<div class="search"><label for="q" style="position:absolute;left:-9999px">Search picks</label><input id="q" type="search" placeholder="Search, e.g. puzzle, joint, harness"><button class="ghost" id="reset" type="button">Reset</button><span class="count" id="count" aria-live="polite"></span></div>
</div></section>
<section class="band" style="padding-top:20px"><div class="wrap"><div class="shelf" id="shelf"></div>{NOTE}</div></section>
<section class="band dark" id="aisles"><div class="wrap"><h2>Shop by price aisle</h2>
<div class="aisles" style="margin-bottom:22px">{"".join(f'<a class="aisle" href="{aisle_pages[("dog",a)][0]}">{AISLES[a][0]}<small>for dogs · {len(aisle_pages[("dog",a)][1])} picks</small></a>' for a in AORDER if ("dog",a) in aisle_pages)}</div>
<div class="aisles">{"".join(f'<a class="aisle" href="{aisle_pages[("cat",a)][0]}">{AISLES[a][0]}<small>for cats · {len(aisle_pages[("cat",a)][1])} picks</small></a>' for a in AORDER if ("cat",a) in aisle_pages)}</div>
</div></section>
<section class="band"><div class="wrap"><h2>Popular shelves</h2><div class="tiles">
{"".join(f'<a class="tile" href="{v[0]}">{E(t)}<small>{len(v[1])} picks</small></a>' for t, v in [("Toys for power chewers", need_pages[("dog","chewer")]), ("Indoor cat enrichment", need_pages[("cat","indoor")]), ("Senior dog comfort", need_pages[("dog","senior")]), ("For anxious dogs", need_pages[("dog","anxious")]), ("Dog supplements", cat_pages[("dog","supplements")]), ("Puppy essentials", need_pages[("dog","young")]), ("Cat toys", cat_pages[("cat","toys")]), ("Dog toys under $25", combo_pages[("dog","toys","25")])])}
</div><h2 style="margin-top:30px">Guides</h2><div class="tiles">{"".join(f'<a class="tile" href="g/{g[0]}.html">{E(g[1])}<small>Guide</small></a>' for g in GUIDES)}</div></div></section>
<script>
{{
const P={json.dumps(finder_data)};
const CATS={json.dumps(CATS)};
const NEEDS={json.dumps({k: v[0] for k, v in NEEDS.items()})};
const AIS={json.dumps({k: v[0] for k, v in AISLES.items()})};
const ORD={json.dumps(AORDER)};
const ICON={json.dumps(ICON)};
const PETS=[["all","Dogs and cats"],["dog","Dog"],["cat","Cat"]];
const st={{pet:"all",cat:"all",bud:"all",sit:new Set(),q:""}};
try{{const s=JSON.parse(localStorage.getItem("pfp")||"null");if(s){{st.pet=s.pet||"all";st.cat=s.cat||"all";st.bud=s.bud||"all";st.sit=new Set(s.sit||[])}}}}catch(e){{}}
const save=()=>{{try{{localStorage.setItem("pfp",JSON.stringify({{pet:st.pet,cat:st.cat,bud:st.bud,sit:[...st.sit]}}))}}catch(e){{}}}};
const esc=s=>String(s).replace(/[&<>"']/g,c=>({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[c]));
const chips=(id,list,on)=>{{document.getElementById(id).innerHTML=list.map(([k,v])=>`<button type="button" class="chip" data-k="${{k}}" aria-pressed="${{on(k)}}">${{esc(v)}}</button>`).join("")}};
const drawChips=()=>{{chips("pet",PETS,k=>st.pet===k);chips("cat",[["all","Everything"],...Object.entries(CATS)],k=>st.cat===k);chips("bud",[["all","Any"],...ORD.map(a=>[a,AIS[a]])],k=>st.bud===k);chips("sit",Object.entries(NEEDS),k=>st.sit.has(k))}};
const inB=(a,b)=>b==="all"||(b==="150"?a==="150":a!=="150"&&ORD.indexOf(a)<=ORD.indexOf(b));
const who={{both:"Dogs and cats",dog:"Dogs",cat:"Cats"}};
const draw=()=>{{
 const q=st.q.trim().toLowerCase();
 const L=P.filter(p=>(st.pet==="all"||p[1]===st.pet||p[1]==="both")&&(st.cat==="all"||p[2]===st.cat)&&inB(p[4],st.bud)&&[...st.sit].every(s=>p[3].includes(s))&&(!q||(p[0]+" "+p[5]+" "+CATS[p[2]]+" "+p[3].map(s=>NEEDS[s]).join(" ")).toLowerCase().includes(q)));
 document.getElementById("count").textContent=L.length+(L.length===1?" pick":" picks");
 const sh=document.getElementById("shelf");
 if(!L.length){{sh.innerHTML='<div class="empty"><h3>No picks match all of that</h3><p>Try removing a filter or two.</p><button class="ghost" type="button" data-reset>Clear filters</button></div>';return}}
 sh.innerHTML=L.map(p=>{{const [bg,fg,svg]=ICON[p[2]];const tags=p[3].map(s=>`<span class="tag">${{esc(NEEDS[s])}}</span>`).join("");const L5=p[9]&&Date.now()-p[9][4]<864e5?p[9]:null;const pic=L5&&L5[0]?`<div class="live pic">${{L5[3]>=5?`<span class="off">-${{L5[3]}}%</span>`:""}}<img src="${{esc(L5[0])}}" alt="${{esc(p[0])}}" loading="lazy"></div>`:"";const pr=L5&&L5[1]?`<div class="live"><div class="price">${{esc(L5[1])}}${{L5[2]?`<span class="was">List: <s>${{esc(L5[2])}}</s></span>`:""}}</div><div class="asof">Amazon.com price as of ${{esc(L5[5])}} · <a href="about.html#prices">Details</a></div></div>`:"";return `<article class="card">${{pic}}<div class="top"><div class="ic" style="background:${{bg}};color:${{fg}}"><svg viewBox="0 0 32 32" aria-hidden="true">${{svg}}</svg></div><div><h3><a href="${{esc(p[8])}}">${{esc(p[0])}}</a></h3><div class="meta">${{who[p[1]]}} · ${{esc(CATS[p[2]])}}${{L5?"":" · "+esc(AIS[p[4]])+" (typical)"}}</div></div></div><p>${{esc(p[5])}}</p>${{tags?`<div class="tags">${{tags}}</div>`:""}}<div class="warn"><strong>Heads-up:</strong> ${{esc(p[6])}}</div>${{pr}}<a class="buy" href="${{esc(p[7])}}" target="_blank" rel="sponsored nofollow noopener">See today's price on Amazon</a></article>`}}).join("");
}};
const grp=(id,fn)=>document.getElementById(id).addEventListener("click",e=>{{const b=e.target.closest(".chip");if(!b)return;fn(b.dataset.k);save();drawChips();draw()}});
grp("pet",k=>st.pet=k);grp("cat",k=>st.cat=k);grp("bud",k=>st.bud=k);grp("sit",k=>st.sit.has(k)?st.sit.delete(k):st.sit.add(k));
document.getElementById("q").addEventListener("input",e=>{{st.q=e.target.value;draw()}});
const reset=()=>{{st.pet="all";st.cat="all";st.bud="all";st.sit.clear();st.q="";document.getElementById("q").value="";save();drawChips();draw()}};
document.getElementById("reset").addEventListener("click",reset);
document.getElementById("shelf").addEventListener("click",e=>{{if(e.target.closest("[data-reset]"))reset()}});
drawChips();draw();
}}
</script>'''
page("index.html", f"{SITE}: honest picks for dogs and cats", "Find the right toy, chew, treat, supplement or gear for your dog or cat in 30 seconds, with honest notes on who each pick suits.", home)

# ---------------- Pinterest pins + RSS feeds ----------------
def first(t): return t.split(". ")[0].rstrip(".") + "."
FEEDS = {"dogs": ("Dog picks", []), "cats": ("Cat picks", []), "guides": ("Pet guides", [])}
PINS = {}  # page path -> (title, kicker, lines, cat, feed, rss title, desc)
for p in PRODS:
    pets = ["dog", "cat"] if p["pet"] == "both" else [p["pet"]]
    good = ", ".join(NEEDS[n][0].lower() for n in p["needs"])
    kick = CATS[p["cat"]] + " for dogs and cats" if p["pet"] == "both" else PETW[p["pet"]][0] + " " + CATS[p["cat"]].lower()
    PINS[p["url"]] = (p["name"], kick, [first(p["why"]), "Good for: " + good if good else first(p["heads"])], p["cat"],
                      "cats" if p["pet"] == "cat" else "dogs", f"{p['name']}: who it's for and when to skip it", p["why"] + " " + p["heads"])
for (pet, c), (path, items) in cat_pages.items():
    T = cat_title(pet, c)
    PINS[path] = (f"The best {T.lower()}, picked by need", f"{len(items)} honest picks", [first(CAT_INTRO[(pet, c)])], c, pet + "s", f"The best {T.lower()}: {len(items)} honest picks", CAT_INTRO[(pet, c)])
for (pet, c, a), (path, items) in combo_pages.items():
    T = cat_title(pet, c); A = AISLES[a][0]
    PINS[path] = (f"{T} {A.lower()}", f"{len(items)} picks", [first(CAT_INTRO[(pet, c)])], c, pet + "s", f"{T} {A.lower()}: {len(items)} honest picks", CAT_INTRO[(pet, c)])
for (pet, n), (path, items) in need_pages.items():
    label = NEEDS[n][1 if pet == "dog" else 2]
    PINS[path] = (f"The best products for {label}", f"{len(items)} picks", [first(NEED_INTRO[n])], "guide", pet + "s", f"The best products for {label}: {len(items)} picks", NEED_INTRO[n])
for (pet, a), (path, items) in aisle_pages.items():
    A = AISLES[a][0]
    PINS[path] = (f"{PETW[pet][0]} gifts {A.lower()}", f"{len(items)} picks", [f"Toys, treats and gear for {PETW[pet][1].lower()} that typically cost {A.lower()}."], "treats", pet + "s", f"{PETW[pet][0]} gifts {A.lower()}: {len(items)} picks", f"Gift ideas for {PETW[pet][1].lower()} {A.lower()}, hand-picked with honest notes.")
for gslug, title, pet, lead, steps, picks in GUIDES:
    PINS[f"g/{gslug}.html"] = (title, "Guide", [first(lead)], "guide", "guides", title, lead + " " + " ".join(h + "." for h, _ in steps))
for pet in ("dog", "cat"):
    PINS[f"{pet}s.html"] = (f"Everything we'd buy for {PETW[pet][1].lower()}", "By need and budget", ["Toys, chews, treats, supplements, gear and grooming."], "toys", None, None, None)
for path, t in [("index.html", "Honest picks for dogs and cats"), ("guides.html", "Pet buying guides"), ("about.html", "How we pick"), ("privacy.html", "Privacy")]:
    PINS[path] = (t, "Picked for Paws", ["The right toy, chew or supplement, picked in 30 seconds."], "guide", None, None, None)
for path, (t, k, ln, c, feed, rt, desc) in PINS.items():
    img = pin_path(path)
    pins.make_pin(os.path.join(OUT, img), t, k, ln, c, photo=photos.pin_file(path, PH, OUT))
    if feed: FEEDS[feed][1].append({"title": rt, "desc": desc, "link": path, "img": img, "kind": "p" if path.startswith("p/") else "x"})
for k, (b, items) in FEEDS.items():  # mix product pins with list pages: 2 products, then 1 list page
    ps = [i for i in items if i["kind"] == "p"]; xs = [i for i in items if i["kind"] != "p"]
    mixed = []
    while ps or xs:
        mixed += ps[:2]; ps = ps[2:]
        mixed += xs[:1]; xs = xs[1:]
    FEEDS[k] = (b, mixed)
if HOLIDAY_ON:
    for pet, k in (("dog", "dogs"), ("cat", "cats")):
        b, items = FEEDS[k]
        g = HOLIDAY_GUIDES[pet]; t = next(x[1] for x in GUIDES if f"g/{x[0]}.html" == g); lead = next(x[3] for x in GUIDES if f"g/{x[0]}.html" == g)
        gift = [{"title": t, "desc": lead, "link": g, "img": pin_path(g), "kind": "x"}]
        gift += [i for i in items if re.match(rf"{pet}-gifts-", i["link"])]
        rest = [i for i in items if i not in gift]
        FEEDS[k] = (b, rest[:4] + gift + rest[4:])  # the first 4 went out on launch day; keep them in place
pins.write_feeds(OUT, DOMAIN, SITE, FEEDS, datetime.date.fromisoformat(LAUNCH))

# ---------------- sitemap, robots, copy css ----------------
shutil.copy("style.css", os.path.join(OUT, "style.css"))
sm = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + "".join(
    f"<url><loc>{DOMAIN}/{'' if p == 'index.html' else p}</loc><lastmod>{TODAY}</lastmod></url>\n" for p in sorted(set(PAGES))) + "</urlset>\n"
open(os.path.join(OUT, "sitemap.xml"), "w").write(sm)
open(os.path.join(OUT, "CNAME"), "w").write(DOMAIN.split("//")[1] + "\n")
open(os.path.join(OUT, "robots.txt"), "w").write(f"User-agent: *\nAllow: /\n\nSitemap: {DOMAIN}/sitemap.xml\n")
print(f"{len(PINS)} pins; feeds: " + ", ".join(f"{k} {len(v[1])}" for k, v in FEEDS.items()))
print(f"{len(set(PAGES))} pages: {len(cat_pages)} category, {len(combo_pages)} category x budget, {len(need_pages)} need, {len(aisle_pages)} budget, {len(PRODS)} product, {len(GUIDES)} guides")
