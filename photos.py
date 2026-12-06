"""Real pet photos for Picked for Paws.

All photos are from Unsplash under the Unsplash License (free for commercial use, no permission needed).
They are downloaded into site/photos/ when the site builds. If a download fails, that page simply
shows no photo, so a photo problem can never break the site.
"""
import os, urllib.request

# key: (Unsplash image id, Unsplash photo page id, alt text)
PHOTOS = {
    "hero": ("photo-1450778869180-41d0601e046e", "9gz3wfHr65U", "A white dog and a grey tabby cat cuddling on the grass"),
    "both": ("photo-1573435567032-ff5982925350", "7QjU_u2vGDs", "A grey tabby cat lying on a sofa next to a brown and white dog"),
    "dogs": ("photo-1548199973-03cce0bbc87b", "T-0EW-SEbsE", "Two small dogs trotting down a dirt road"),
    "dog_play": ("photo-1710477625807-ea279fba82e4", "DCApEpsDxZE", "A dog playing with a tennis ball and a toy on the lawn"),
    "dog_run": ("photo-1661091856780-88d7d4091c83", "PJoo7KF41A0", "A dog running across a field with a red ball"),
    "dog_chew": ("photo-1741230081551-bc93d6094c43", "hHx2b2mMCvI", "A dog happily chewing on a bone"),
    "dog_treat": ("photo-1778703939325-333519519bd4", "dv7P6xHocKo", "A black dog looking up at a treat"),
    "senior_dog": ("photo-1642303009699-7d7fd6d4a243", "uXkJ41D5piY", "An older dog resting on a couch"),
    "dog_walk": ("photo-1765717545212-c9c619ad89ba", "mPAQXAliiFw", "A golden retriever on a leash by the water"),
    "dog_groom": ("photo-1611173622933-91942d394b04", "ZVdZw2p08y4", "A small dog wrapped in a pink towel after a bath"),
    "puppy": ("photo-1507146426996-ef05306b995a", "ngqyo2AYYnE", "A golden puppy sitting on the floor"),
    "dog_rest": ("photo-1639029187205-8fc7e01b1a97", "KiGNhec8ni4", "A dog lying on a bed next to a red toy"),
    "dog_gifts": ("photo-1722257401181-a04cc4df36f8", "AlRhopd1riM", "Two dogs playing with a ball in the grass"),
    "cats": ("photo-1478098711619-5ab0b478d6e6", "cWOzOnSoh6Q", "A close-up of a tabby cat"),
    "cat_play": ("photo-1638826595775-e2eae86cda8e", "RjevsjqTBk8", "A cat playing with a toy on the floor"),
    "kitten": ("photo-1691351942745-0e2858a09bf3", "DXcB_WUBfYY", "A small kitten playing with a toy on a bed"),
    "cat_window": ("photo-1681741179058-e8a7a7cf77a9", "A77_yR2gwD0", "A cat sitting on a window sill looking outside"),
    "senior_cat": ("photo-1514993808123-26d90301ceaf", "i5wk7pPTarY", "A calico cat napping on a green armchair"),
    "cat_treat": ("photo-1683871287549-852bcc3878b2", "Hy9Pd4iSeTM", "Two kittens eating from a bowl"),
    "cat_rest": ("photo-1517451330947-7809dead78d5", "WJ6fmN1D-h0", "A silver tabby cat resting on a pillow by a window"),
    "cat_groom": ("photo-1622927401467-a20d7a7c377e", "Sn9nz1ExErE", "A white cat lying on a soft grey blanket"),
    "cat_gifts": ("photo-1599572739984-8ae9388f23b5", "b1-JDjIq_00", "An orange tabby cat playing in the grass"),
}

# (page path or path prefix, photo key). First match wins. Product pages get no photo,
# so a photo is never mistaken for the product itself.
ROUTES = [
    ("index.html", "hero"), ("guides.html", "both"), ("about.html", "hero"),
    ("g/toys-for-power-chewers", "dog_chew"), ("g/pet-supplements-ask-your-vet", "both"),
    ("g/indoor-cat-enrichment", "cat_window"), ("g/new-puppy-checklist", "puppy"),
    ("g/calming-an-anxious-dog", "dog_rest"), ("g/senior-dog-comfort", "senior_dog"),
    ("dogs.html", "dogs"), ("cats.html", "cats"),
    ("dog-toys", "dog_play"), ("dog-chews", "dog_chew"), ("dog-treats", "dog_treat"),
    ("dog-supplements", "senior_dog"), ("dog-gear", "dog_walk"), ("dog-grooming", "dog_groom"), ("dog-gifts", "dog_gifts"),
    ("cat-toys", "cat_play"), ("cat-chews", "cat_play"), ("cat-treats", "cat_treat"),
    ("cat-supplements", "senior_cat"), ("cat-gear", "cat_window"), ("cat-grooming", "cat_groom"), ("cat-gifts", "cat_gifts"),
    ("puppies", "puppy"), ("senior-dogs", "senior_dog"), ("power-chewers", "dog_chew"), ("bored-dogs", "dog_rest"),
    ("anxious-dogs", "dog_rest"), ("high-energy-dogs", "dog_run"), ("indoor-dogs", "dog_rest"),
    ("kittens", "kitten"), ("senior-cats", "senior_cat"), ("bored-cats", "cat_play"), ("anxious-cats", "cat_rest"),
    ("indoor-cats", "cat_window"), ("high-energy-cats", "cat_play"),
]


def fetch(out):
    """Download every photo into out/photos/. Returns the set of keys that are available."""
    folder = os.path.join(out, "photos")
    os.makedirs(folder, exist_ok=True)
    have = set()
    for key, (img, _, _) in PHOTOS.items():
        dest = os.path.join(folder, key + ".jpg")
        if os.path.exists(dest) and os.path.getsize(dest) > 1000:
            have.add(key); continue
        url = f"https://images.unsplash.com/{img}?w=1400&h=933&fit=crop&q=72&fm=jpg"
        for _ in range(2):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "pickedforpaws-site-build"})
                with urllib.request.urlopen(req, timeout=25) as r:
                    data = r.read()
                if len(data) > 1000:
                    open(dest, "wb").write(data); have.add(key); break
            except Exception as e:
                print(f"photo {key}: {e}")
    print(f"{len(have)} of {len(PHOTOS)} photos available")
    return have


def key_for(path):
    for prefix, key in ROUTES:
        if path == prefix or path.startswith(prefix):
            return key
    return None


def figure(path, have, r):
    key = key_for(path)
    if not key or key not in have:
        return ""
    img, pid, alt = PHOTOS[key]
    return (f'<figure class="ph"><img src="{r}photos/{key}.jpg" alt="{alt}" width="1400" height="933">'
            f'<figcaption>Photo: <a href="https://unsplash.com/photos/{pid}" rel="nofollow noopener" target="_blank">Unsplash</a></figcaption></figure>')


def pin_file(path, have, out):
    key = key_for(path)
    return os.path.join(out, "photos", key + ".jpg") if key and key in have else None
