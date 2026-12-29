"""Cerca carte PSA 10 in vendita, verifica i seriali e calcola il valore di mercato.

Gira su GitHub Actions. Le chiavi arrivano dai secrets, i risultati finiscono nel branch `data`.
Usa solo API ufficiali: eBay Browse, PSA Public API, PokeInvest, cambi BCE.
"""
import base64, io, json, os, re, statistics, sys, time, unicodedata
import urllib.error, urllib.parse, urllib.request
from collections import Counter
from datetime import datetime, timezone
from xml.etree import ElementTree

HERE = os.path.dirname(os.path.abspath(__file__))
EU = set("AT BE BG HR CY CZ DK EE FI FR DE GR HU IE IT LV LT LU MT NL PL PT RO SK SI ES SE".split())
CATEGORY = "183454"  # CCG Individual Cards
SUFFIX = set("v vmax vstar ex gx lv x break star prime legend tag team holo".split())
EXCLUDE = re.compile(
    r"\b(proxy|replica|custom|fan ?art|orica|lot|lotto|bundle|repack|mystery|psa ?ready|candidate|"
    r"potential|potenziale|empty|vuot[ao]|case only|label only|metal card|gold plated|digital)\b|10\s*\?", re.I)
PSA10 = re.compile(r"\bPSA\s*[-:]?\s*(?:GEM\s*(?:MT|MINT)?\s*)?10\b", re.I)
OTHER_GRADE = re.compile(r"\b(?:PSA\s*[1-9](?:\.5)?(?!\d)|BGS|CGC|SGC|TAG\s*10|ACE\s*10|PCA|GRAAD|AOG)\b", re.I)


class ApiError(Exception):
    def __init__(self, status, body=""):
        super().__init__(f"HTTP {status}: {body[:160]}")
        self.status, self.body = status, body


def http(url, headers=None, data=None, method=None, raw=False, tries=3):
    for i in range(tries):
        try:
            req = urllib.request.Request(url, data=data, method=method,
                                         headers={"User-Agent": "poke-psa10-hunter", **(headers or {})})
            with urllib.request.urlopen(req, timeout=40) as r:
                body = r.read()
                return body if raw else (json.loads(body) if body.strip() else None)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf8", "replace")
            if e.code in (500, 502, 503, 504) and i < tries - 1:
                time.sleep(2 * (i + 1)); continue
            raise ApiError(e.code, body)
        except (urllib.error.URLError, TimeoutError) as e:
            if i == tries - 1:
                raise ApiError(0, str(e))
            time.sleep(2 * (i + 1))


# ---------- testo ----------
def norm(s):
    s = unicodedata.normalize("NFKD", (s or "").replace("♀", " f").replace("♂", " m"))
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", " ", re.sub(r"['’.]", "", s)).strip()


def toks(s):
    return norm(s).split()


def has_name(text, name):
    """'Mew' non deve trovare 'Mewtwo', 'Porygon' non deve trovare 'Porygon-Z'."""
    t, n = f" {norm(text)} ", norm(name)
    if n == "porygon":
        return bool(re.search(r" porygon (?![z2] )", t))
    return f" {n} " in t


def norm_num(s):
    s = re.sub(r"[^A-Z0-9]", "", str(s or "").split("/")[0].upper())
    m = re.fullmatch(r"([A-Z]*)0*(\d+)([A-Z]*)", s)
    return "".join(m.groups()) if m else s


def title_numbers(title):
    out = []
    for p in (r"\b([A-Z]{0,4}\d{1,3}[a-z]?)\s*/\s*[A-Z]{0,4}-?[A-Z]?\d{1,3}\b", r"#\s*([A-Z]{0,4}\d{1,3}[a-z]?)\b",
              r"\b((?:SWSH|SVP|SM|XY|BW|DP|HGSS|TG|GG|SV|MEP)\s?\d{2,3})\b", r"\bNo\.?\s?(\d{1,3})\b",
              r"(?<![\d/.])\b(\d{3})\b(?!\s*/)"):
        for m in re.finditer(p, title, re.I):
            n = norm_num(m.group(1))
            if n and n not in out:
                out.append(n)
    return out


# ---------- abbinamento annuncio -> carta del catalogo ----------
JP = re.compile(r"\b(japanese|japan|jpn|jp|giapponese|japonais|japonesa?|japanisch)\b", re.I)
OTHER_LANG = re.compile(r"\b(chinese|korean|thai|indonesian|cinese|coreana?|german|deutsch|french|fran[cç]ais|"
                        r"spanish|espa[nñ]ol|italian[oa]?|portuguese|dutch)\b", re.I)
VARIANTS = {"1st edition": re.compile(r"\b(1st|first|1a|prima)\s*(ed\b|edition|edizione)|1\.\s*edition", re.I),
            "shadowless": re.compile(r"shadowless", re.I),
            "reverse holo": re.compile(r"\breverse|\brev\b", re.I)}
SET_NOISE = set("the and pokemon japanese set of".split())


def match_card(cards, title, cert=None):
    """Ritorna (carta, affidabile). Nel dubbio sceglie il valore piu' basso o nessuna carta."""
    brand = f"{cert.get('Year','')} {cert.get('Brand','')} {cert.get('Variety') or ''}" if cert else ""
    full = f"{title} {cert.get('Subject','')} {brand}" if cert else title
    if cert and re.fullmatch(r"pokemon (game|base set)", norm(cert.get("Brand"))):
        brand += " base set"
    nums = [norm_num(cert["CardNumber"])] if cert and cert.get("CardNumber") else title_numbers(title)
    source = cert.get("Brand", "") if cert else title
    if OTHER_LANG.search(source):
        return None, False
    jp, words, hits = bool(JP.search(source)), set(toks(full)), []
    variant_src = f"{cert.get('Variety') or ''} {cert.get('Brand','')}" if cert else title
    for c in cards:
        if c.get("type") != "card" or norm_num(c.get("number")) not in nums:
            continue
        if jp != ("japan" in norm(c["set"])):
            continue
        base = re.sub(r"\[.*?\]|\(.*?\)|#\S+", " ", c["name"])
        if any(t not in words for t in toks(base) if t not in SUFFIX):
            continue
        tags = " ".join(re.findall(r"\[(.*?)\]", c["name"])).lower()
        if any((v in tags) != bool(rx.search(variant_src)) for v, rx in VARIANTS.items()):
            continue
        st = [t for t in toks(c["set"]) if t not in SET_NOISE] or toks(c["set"])
        in_brand = bool(cert) and all(t in toks(brand) for t in st)
        in_title = all(t in words for t in st)
        if in_brand or in_title:
            hits.append((in_brand, frozenset(st), sum(t in words for t in toks(base)), c))
    if any(h[0] for h in hits):
        hits = [h for h in hits if h[0]]
    hits = [h for h in hits if not any(h[1] < o[1] for o in hits)]
    if not hits:
        return None, False
    best = max(h[2] for h in hits)
    hits = [h for h in hits if h[2] == best]
    hits.sort(key=lambda h: h[3].get("psa_10_usd") or 0)
    return hits[0][3], len(hits) == 1


# ---------- fonti ----------
class Ebay:
    def __init__(self, cid, secret):
        auth = base64.b64encode(f"{cid}:{secret}".encode()).decode()
        r = http("https://api.ebay.com/identity/v1/oauth2/token",
                 {"Authorization": "Basic " + auth, "Content-Type": "application/x-www-form-urlencoded"},
                 urllib.parse.urlencode({"grant_type": "client_credentials",
                                         "scope": "https://api.ebay.com/oauth/api_scope"}).encode())
        self.token = r["access_token"]

    def headers(self, market, country):
        return {"Authorization": "Bearer " + self.token, "X-EBAY-C-MARKETPLACE-ID": market,
                "X-EBAY-C-ENDUSERCTX": "contextualLocation=" + urllib.parse.quote(f"country={country}")}

    def search(self, name, market, country, min_price):
        q = urllib.parse.urlencode({
            "q": f"{name} PSA 10", "category_ids": CATEGORY, "limit": 200,
            "filter": f"conditionIds:{{2750}},buyingOptions:{{FIXED_PRICE}},deliveryCountry:{country},"
                      f"price:[{min_price}],priceCurrency:{ {'EBAY_US':'USD','EBAY_GB':'GBP'}.get(market,'EUR') }"})
        r = http("https://api.ebay.com/buy/browse/v1/item_summary/search?" + q, self.headers(market, country))
        return r.get("itemSummaries", [])

    def item(self, item_id, market, country):
        return http("https://api.ebay.com/buy/browse/v1/item/" + urllib.parse.quote(item_id, safe=""),
                    self.headers(market, country))


class Psa:
    """Controlla solo la validita' dei seriali. I dati PSA restano in memoria per la durata della ricerca:
    non vengono salvati, pubblicati o usati per stimare il valore. Si conserva solo l'esito.
    Indirizzo e nomi dei campi arrivano dal secret PSA_CONFIG, perche' la documentazione PSA e' riservata."""
    NEEDED = {"subject": "Subject", "card_number": "CardNumber", "set": "Brand", "grade": "CardGrade"}
    OPTIONAL = {"year": "Year", "variety": "Variety"}

    def __init__(self, key, config):
        key = (key or "").strip().strip("\"'")
        self.key, self.cache, self.exhausted, self.calls, self.reason, self.answered = key, {}, False, 0, None, False
        try:
            self.config = json.loads(config or "{}")
            ready = all(isinstance(self.config.get(k), str) and self.config[k] for k in ("url", *self.NEEDED))
            ready = ready and self.config["url"].startswith("https://api.collectors.com/") and "{cert}" in self.config["url"]
        except (ValueError, AttributeError, TypeError):
            ready = False
        print(f"PSA: chiave {'presente' if key else 'assente'}, configurazione {'valida' if ready else 'incompleta' if config else 'assente'}")
        if re.search(r"\s|:", key):
            print("PSA: la chiave contiene spazi o testo in piu'")
        if not key or not ready:
            self.stop("PSA non è ancora collegato: conferma i seriali a mano" if not key
                      else "PSA: il secret PSA_CONFIG manca o è incompleto")

    def stop(self, reason):
        self.exhausted, self.reason = True, reason

    @staticmethod
    def pick(data, path):
        for k in path.split("."):
            if isinstance(data, list):
                data = data[int(k)] if k.isdigit() and int(k) < len(data) else None
            else:
                data = data.get(k) if isinstance(data, dict) else None
        return None if isinstance(data, (dict, list)) else data

    def lookup(self, cert):
        """-> ('ok', dati) | ('missing', None) | ('unavailable', None). Nel dubbio non da' mai per valido un seriale."""
        if cert in self.cache:
            return self.cache[cert]
        if self.exhausted:
            return "unavailable", None
        try:
            self.calls += 1
            r = http(self.config["url"].replace("{cert}", cert), {"x-api-key": self.key}, tries=1)
        except ApiError as e:
            print("PSA: HTTP", e.status)
            if e.status == 404 and self.answered:  # l'indirizzo funziona, quindi e' il seriale a mancare
                self.cache[cert] = ("missing", None)
                return self.cache[cert]
            if e.status in (401, 403):
                self.stop("PSA rifiuta la chiave: controlla PSA_API_KEY e che l'accesso sia attivo")
            elif e.status == 429:
                self.stop("Limite giornaliero PSA raggiunto")
            return "unavailable", None
        c = {out: self.pick(r, self.config[k]) for k, out in {**self.NEEDED, **self.OPTIONAL}.items() if self.config.get(k)}
        if any(c.get(out) in (None, "") for out in self.NEEDED.values()):
            self.stop("PSA: i nomi dei campi in PSA_CONFIG non corrispondono alla risposta")
            return "unavailable", None
        number = self.pick(r, self.config["number"]) if self.config.get("number") else cert
        if str(number).lstrip("0") != cert.lstrip("0"):
            return "unavailable", None
        self.answered = True
        if self.config.get("valid") and self.pick(r, self.config["valid"]) is not True:
            self.cache[cert] = ("missing", None)
            return self.cache[cert]
        self.cache[cert] = ("ok", {k: "" if v is None else str(v) for k, v in c.items()})
        return self.cache[cert]


class PokeInvest:
    BASE = "https://www.pokeinvest.io/api/"

    def __init__(self, key, saved=None):
        self.h, self._s = ({"X-API-Key": key} if key else {}), {}
        self.saved, self.calls = saved if saved is not None else {}, 0

    def search(self, q):
        if q not in self._s:
            url = self.BASE + "search?" + urllib.parse.urlencode({"q": q, "limit": 25})
            try:
                self._s[q] = http(url).get("cards", [])
            except ApiError as e:
                if e.status not in (401, 429) or not self.h:
                    raise
                self._s[q] = http(url, self.h).get("cards", [])
        return self._s[q]

    def value(self, cid, days=14):
        """Ultime 100 vendite PSA 10 oppure ultimi 90 giorni, il limite che arriva prima. Se non ce ne sono,
        le ultime vendite disponibili (old). Riusato per `days` giorni, per non consumare le richieste mensili.
        Salva solo statistiche: l'elenco delle vendite non e' ridistribuibile."""
        kept = self.saved.get(cid) or {}
        if "v" in kept and time.time() - kept["t"] < days * 86400:
            return kept["v"]
        v = self.sales(cid, "&days=90")
        if not v["n"]:
            v = {**self.sales(cid, ""), "tcg": v["tcg"], "old": True}
        self.saved[cid] = {"t": time.time(), "v": v}
        return v

    def sales(self, cid, window):
        r = http(f"{self.BASE}sales/{cid}?grade=PSA+10{window}&limit=100", self.h)
        self.calls += 1
        rows = [s for s in r.get("sales", []) if not s.get("outlier") and s.get("price_usd") and s.get("status") != "held"]
        p, d = [s["price_usd"] for s in rows], sorted(s["date"][:10] for s in rows if s.get("date"))
        return {"tcg": r.get("tcgplayer_id"), "n": len(p), "median_usd": statistics.median(p) if p else None,
                "low_usd": min(p, default=None), "high_usd": max(p, default=None), "from": d[0] if d else None, "to": d[-1] if d else None,
                "sources": Counter(source_name(s.get("platform")) for s in rows).most_common()}


def source_name(p):
    p = str(p or "").strip()
    known = {"ebay": "eBay", "tcgplayer": "TCGplayer", "goldin": "Goldin", "pwcc": "PWCC", "fanatics": "Fanatics Collect", "fanaticscollect": "Fanatics Collect"}
    return known.get(re.sub(r"[^a-z]", "", p.lower()), p[:30].capitalize() or "altra fonte")


class CardTrader:
    """Marketplace con API ufficiale. L'abbinamento usa l'id TCGplayer, uguale in PokeInvest."""
    BASE = "https://api.cardtrader.com/api/v2/"

    def __init__(self, token, path):
        self.h, self.seen = {"Authorization": "Bearer " + token}, Counter()
        try:
            data = json.load(open(path))
        except (OSError, ValueError):
            data = self.build()
            json.dump(data, open(path, "w"))
        self.index, self.pictures = data["tcg"], data["pictures"]

    def get(self, path):
        time.sleep(.12)
        return http(self.BASE + path, self.h)

    def build(self):
        rows = lambda r: r.get("array", []) if isinstance(r, dict) else r or []
        game = next(g["id"] for g in rows(self.get("games")) if "pokemon" in norm(f"{g.get('name')} {g.get('display_name')}"))
        out, pictures, sets = {}, {}, [e for e in rows(self.get("expansions")) if e["game_id"] == game]
        for e in sets:
            try:
                for b in rows(self.get(f"blueprints/export?expansion_id={e['id']}")):
                    if b.get("tcg_player_id"):
                        out.setdefault(str(b["tcg_player_id"]), []).append(b["id"])
                    if b.get("image_url"):
                        num = (b.get("fixed_properties") or {}).get("collector_number") or b.get("version") or ""
                        pictures.setdefault(set_key(e["name"]), []).append([norm(b["name"]), norm_num(num), b["image_url"]])
            except ApiError as err:
                if err.status in (401, 403, 429):
                    raise
        print(f"CardTrader: indice di {len(out)} carte da {len(sets)} espansioni")
        return {"tcg": out, "pictures": pictures}

    def picture(self, card):
        """Immagine per le carte senza id TCGplayer: stesso set e stesso nome, solo se il risultato e' univoco."""
        name = norm(re.sub(r"\[.*?\]|#\S+", " ", card["name"]))
        same = [x for x in self.pictures.get(set_key(card["set"]), []) if x[0] == name or x[0].startswith(name + " ")]
        exact = [x for x in same if x[1] and x[1] == norm_num(card.get("number"))]
        urls = {x[2] for x in exact or same}
        if len(urls) != 1:
            return None
        url = urllib.parse.urljoin("https://www.cardtrader.com/", urls.pop())
        return url if re.match(r"https://([a-z0-9-]+\.)?cardtrader\.com/", url) else None

    def offers(self, card, tcg, rates):
        out, seen = [], self.seen
        ids = self.index.get(str(tcg), [])
        seen["carte"] += bool(ids)
        for bp in ids[:3]:
            for p in (self.get(f"marketplace/products?blueprint_id={bp}") or {}).get(str(bp), []):
                seen["offerte"] += 1
                if p.get("graded"):
                    seen["gradate"] += 1
                    d = p.get("description") or ""
                    seen["psa10"] += bool(PSA10.search(d))
                l = ct_listing(p, bp, card, rates, seen)
                if l:
                    out.append(l)
        return out


def set_key(name):
    return " ".join(sorted(set(toks(name)) - {"pokemon", "japanese", "the", "of", "and", "set"}))


def ct_listing(p, bp, card, rates, why=None):
    """Solo PSA 10 della stessa lingua e variante, da venditori professionali o ammessi a CardTrader Zero."""
    why = Counter() if why is None else why
    text = f"{p.get('description') or ''} {p['graded'] if isinstance(p.get('graded'), str) else ''}"
    if not p.get("graded") or not PSA10.search(text) or OTHER_GRADE.search(text) or EXCLUDE.search(text) or (p.get("bundle_size") or 1) > 1:
        return None
    props, name = p.get("properties_hash") or {}, card["name"].lower()
    lang = next((str(v).lower() for k, v in props.items() if k.endswith("language")), None)
    if lang not in (("jp", "ja") if "japan" in norm(card["set"]) else ("en",)):
        why["altra lingua"] += 1
        return None
    for key, tag in (("first_edition", "1st edition"), ("reverse", "reverse holo")):
        if any(key in k and bool(v) != (tag in name) for k, v in props.items()):
            why["altra variante"] += 1
            return None
    u, price = p.get("user") or {}, p.get("price") or {}
    pro = str(u.get("user_type") or "").startswith("pro")
    if not (pro or u.get("can_sell_via_hub")) or price.get("currency") not in rates:
        why["venditore senza garanzie"] += 1
        return None
    m = re.search(r"(?<!\d)\d{7,9}(?!\d)", text)
    return {"platform": "CardTrader", "title": p.get("name_en") or card["name"], "url": f"https://www.cardtrader.com/it/cards/{bp}", "image": None,
            "price_eur": round(price["cents"] / 100 / rates[price["currency"]], 2), "ship_eur": None, "country": u.get("country_code"),
            "seller": u.get("username"), "feedback_pct": None, "feedback_n": None, "sure": True, "cert": m.group(0) if m else None,
            "trust": " e ".join(["venditore professionale"] * pro + ["acquisto protetto CardTrader Zero"] * bool(u.get("can_sell_via_hub")))}


def ecb_rates():
    x = ElementTree.fromstring(http("https://www.ecb.europa.eu/stats/eurofxref/eurofxref-daily.xml", raw=True))
    return {"EUR": 1.0, **{e.get("currency"): float(e.get("rate")) for e in x.iter() if e.get("currency")}}


# ---------- lettura seriale dalla foto ----------
CERT_URL = re.compile(r"psacard\.com/cert/(\d{7,9})", re.I)


def read_photo(data):
    """-> (seriali da QR/codice a barre, seriali letti con OCR)"""
    import zxingcpp, pytesseract
    from PIL import Image, ImageOps
    im = ImageOps.exif_transpose(Image.open(io.BytesIO(data))).convert("L")
    coded, ocr = [], []
    for scale in (1, 2):
        big = im.resize((im.width * scale, im.height * scale)) if scale > 1 else im
        for b in zxingcpp.read_barcodes(big):
            m = CERT_URL.search(b.text) or re.fullmatch(r"0*(\d{7,9})", b.text.strip())
            if m and m.group(1) not in coded:
                coded.append(m.group(1))
        if coded:
            return coded, []
    top = im.crop((0, 0, im.width, int(im.height * .42)))
    f = max(1, min(3, 2400 / top.width))
    top = ImageOps.autocontrast(top.resize((int(top.width * f), int(top.height * f))))
    for psm in (11, 6):
        for m in re.findall(r"(?<!\d)\d{8,9}(?!\d)", pytesseract.image_to_string(top, config=f"--psm {psm}")):
            if m not in ocr:
                ocr.append(m)
    return [], ocr


def big_image(url):
    return re.sub(r"/s-l\d+\.", "/s-l1600.", url)


def photo_certs(urls):
    coded, ocr = [], []
    for u in urls[:4]:
        if not re.match(r"https://[a-z0-9.-]+\.ebayimg\.com/", u):
            continue
        try:
            c, o = read_photo(http(big_image(u), raw=True, tries=2))
        except Exception as e:  # foto illeggibile: si passa alla successiva
            print("  foto saltata:", type(e).__name__, str(e)[:80]); continue
        coded += [x for x in c if x not in coded]
        ocr += [x for x in o if x not in ocr]
        if coded:
            break
    return coded, ocr


def declared_cert(item):
    for d in item.get("conditionDescriptors") or []:
        if re.search(r"certif|27503|zertif", str(d.get("name", "")), re.I):
            m = re.search(r"\d{7,9}", json.dumps(d.get("values", [])))
            if m:
                return m.group(0)


def is_ten(cert):
    return bool(re.search(r"(?<!\d)10(?!\d)", f"{cert.get('CardGrade')} {cert.get('GradeDescription') or ''}"))


def verify(psa, name, coded, ocr, declared):
    """Stato del seriale: verified | mismatch | missing | unreadable | unchecked"""
    if len(coded) > 1:
        return "mismatch", None, None, "Nelle foto compaiono più seriali diversi"
    if coded and declared and coded[0] != declared:
        return "mismatch", coded[0], None, f"Il seriale in foto non coincide con quello dichiarato ({declared})"
    if coded:
        cands = [(coded[0], True)]
    elif declared and declared in ocr:
        cands = [(declared, True)]
    else:
        cands = [(c, False) for c in ocr[:2]]
    if not cands:
        return "unreadable", declared, None, "Seriale non leggibile nelle foto"
    for num, sure in cands:
        st, c = psa.lookup(num)
        if st == "unavailable":
            return "unchecked", num, None, None
        if st == "ok":
            if has_name(c.get("Subject"), name) and is_ten(c):
                return "verified", num, c, None
            if sure:
                return "mismatch", num, None, "Il seriale non corrisponde a carta e voto dell'annuncio"
        elif sure:
            return "missing", num, None, "Il seriale non esiste o non è valido su PSA"
    return "unreadable", None, None, "Seriale non leggibile con certezza nelle foto"


# ---------- ricerca ----------
def summarise(it, market, rates):
    def eur(m):
        return round(float(m["value"]) / rates[m["currency"]], 2) if m and m.get("currency") in rates else None
    ship = next((eur(o.get("shippingCost")) for o in it.get("shippingOptions") or [] if o.get("shippingCost")), None)
    s = it.get("seller") or {}
    return {"platform": "eBay", "market": market, "id": it["itemId"], "title": it["title"], "url": it["itemWebUrl"].split("?")[0],
            "image": (it.get("image") or {}).get("imageUrl"), "price_eur": eur(it.get("price")), "ship_eur": ship,
            "country": (it.get("itemLocation") or {}).get("country"), "seller": s.get("username"),
            "feedback_pct": float(s.get("feedbackPercentage") or 0), "feedback_n": int(s.get("feedbackScore") or 0)}


def acceptable(l, name, opt):
    t = l["title"]
    return bool(l["image"] and l["price_eur"] and PSA10.search(t) and not OTHER_GRADE.search(t)
                and not EXCLUDE.search(t) and has_name(t, name)
                and l["feedback_pct"] >= opt["min_pct"] and l["feedback_n"] >= opt["min_n"])


def find_card(pi, name, title, cert=None):
    nums = [norm_num(cert["CardNumber"])] if cert and cert.get("CardNumber") else title_numbers(title)
    for n in nums[:2]:
        c, sure = match_card(pi.search(f"{name} {n}"), title, cert)
        if c:
            return c, sure
    return None, False


def in_eur(v, rates):
    if not v or not v["median_usd"]:
        return None
    return {k: v.get(k) for k in ("n", "from", "to", "sources", "old")} | {
        k + "_eur": round(v[k + "_usd"] / rates["USD"], 2) for k in ("median", "low", "high")}


def preview(tcg):
    return f"https://tcgplayer-cdn.tcgplayer.com/product/{tcg}_in_400x400.jpg" if str(tcg or "").isdigit() else None


def sibling_picture(pi, card):
    """Stessa carta in un'altra stampa (1st Edition, Glossy...): stesso set, numero e nome, quindi stesso disegno."""
    base = lambda c: norm(re.sub(r"\[.*?\]|#\S+", " ", c["name"]))
    for c in {c["id"]: c for found in pi._s.values() for c in found}.values():
        if c["id"] != card["id"] and c["set"] == card["set"] and c["number"] == card["number"] and base(c) == base(card):
            url = preview(pi.value(c["id"], days=60)["tcg"])
            if url:
                return url
    return None


def is_deal(cost, value, opt):
    """Carta di valore e offerta sensibilmente sotto il valore di mercato."""
    return bool(value and value >= opt["min_value"] and cost <= value * (1 - opt["min_discount"] / 100))


def check_declared(psa, name, l):
    """Seriale dichiarato ma non letto da una foto."""
    l["status"], l["note"] = "unchecked", None
    if not l.get("cert"):
        l["note"] = "il seriale non è indicato, chiedilo al venditore"
        return None
    st, c = psa.lookup(l["cert"])
    if st == "ok" and has_name(c.get("Subject"), name) and is_ten(c):
        l["status"] = "verified"
        return c
    if st == "ok":
        l["status"], l["note"] = "mismatch", "Il seriale non corrisponde a carta e voto dell'annuncio"
    elif st == "missing":
        l["status"], l["note"] = "missing", "Il seriale non esiste o non è valido su PSA"
    return None


def same_card(l, card, cert):
    """Il certificato deve riguardare proprio la carta dell'annuncio."""
    if not match_card([card], f"{l['title']} {card['name']} {card['set']}", cert)[0]:
        l["status"], l["note"] = "mismatch", "Il seriale non corrisponde a carta e voto dell'annuncio"


def leads(pi, name, opt, rates, warnings, ct=None, psa=None):
    """Carte PSA 10 di valore, con le offerte CardTrader e l'eventuale segnalazione di PokeInvest."""
    pool, out = {}, []
    try:
        for q in (name, name + " japanese"):
            for c in pi.search(q):
                if (c.get("type") == "card" and has_name(c["name"], name)
                        and (c.get("psa_10_usd") or 0) / rates["USD"] >= opt["min_value"]):
                    pool[c["id"]] = c
        for c in sorted(pool.values(), key=lambda c: -c["psa_10_usd"])[:40]:
            raw = pi.value(c["id"])
            v, found, asks, links = in_eur(raw, rates), [], {}, {}
            if not v or v["median_eur"] < opt["min_value"]:
                continue
            if ct:
                try:
                    every = ct.offers(c, raw["tcg"], rates)
                    ids = ct.index.get(str(raw["tcg"]), [])
                    links["CardTrader"] = f"https://www.cardtrader.com/it/cards/{ids[0]}" if ids else None
                    asks["CardTrader"] = min((o["price_eur"] for o in every), default=None)
                    offers = [o for o in every if is_deal(o["price_eur"], v["median_eur"], opt)]
                    ct.seen["prezzo non conveniente"] += len(every) - len(offers)
                    for o in every:
                        print(f"  {c['name']} | {c['set']}: {o['price_eur']} EUR, valore {v['median_eur']} ({o['price_eur'] / v['median_eur'] - 1:+.0%})")
                    if offers:
                        v = in_eur(pi.value(c["id"], days=1), rates) or v
                    for o in offers:
                        if is_deal(o["price_eur"], v["median_eur"], opt):
                            k = check_declared(psa, name, o)
                            if k:
                                same_card(o, c, k)
                            found.append(o)
                except ApiError as e:
                    warnings.append("CardTrader: " + ("token non valido, controlla CARDTRADER_TOKEN" if e.status in (401, 403) else f"ricerca non riuscita (HTTP {e.status})"))
                    ct = None
            out.append({"id": c["id"], "name": c["name"], "set": c["set"], "page": c["page_url"], "image": preview(raw["tcg"]) or sibling_picture(pi, c) or (ct.picture(c) if ct else None), "value": v, "asks": asks, "links": links,
                        "listings": found, "lead": True})
    except ApiError as e:
        warnings.append("PokeInvest: dati non disponibili" + (" (chiave non valida o limite esaurito)" if e.status in (401, 403, 429) else f" (HTTP {e.status})"))
    print(f"{name}: carte sopra soglia {len(pool)}, controllate {len(out)}, segnalazioni {sum(len(c['listings']) for c in out)}")
    return out


def scan(pid, name, opt, manual, ebay, psa, pi, rates, ct=None):
    warnings, found, stats = [], {}, {}
    if ebay:
        for m in opt["markets"]:
            try:
                for it in ebay.search(name, m, opt["country"], opt["min_price"]):
                    key = it.get("legacyItemId") or it["itemId"]
                    if key not in found:
                        found[key] = summarise(it, m, rates)
            except ApiError as e:
                warnings.append(f"{m}: ricerca non riuscita (HTTP {e.status})")
    good = [l for l in found.values() if acceptable(l, name, opt)]
    stats.update(found=len(found), passed=len(good))

    cand = []
    for l in good:
        try:
            c, sure = find_card(pi, name, l["title"])
        except ApiError as e:
            warnings.append(f"PokeInvest: ricerca carta non riuscita (HTTP {e.status})"); break
        if c and c.get("psa_10_usd"):
            l["_card"], l["_sure"] = c, sure
            l["_gain"] = c["psa_10_usd"] / rates["USD"] - l["price_eur"] - (l["ship_eur"] or 0)
            cand.append(l)
    stats["matched"] = len(cand)
    ebay_asks = [(l["_card"]["id"], l["price_eur"]) for l in cand]
    cand.sort(key=lambda l: -l["_gain"])
    deals = [l for l in cand if is_deal(l["price_eur"] + (l["ship_eur"] or 0), l["_card"]["psa_10_usd"] / rates["USD"], opt)]
    stats["deals"] = len(deals)
    top = deals[:opt["max_checks"]]
    print(f"{name}: {stats}, da verificare {len(top)}")

    for l in top:
        try:
            item = ebay.item(l["id"], l["market"], opt["country"])
        except ApiError as e:
            l.update(status="unchecked", note=f"Annuncio non leggibile (HTTP {e.status})", cert=None); continue
        imgs = [x["imageUrl"] for x in [item.get("image") or {}, *(item.get("additionalImages") or [])] if x.get("imageUrl")]
        coded, ocr = photo_certs(imgs)
        l["status"], l["cert"], c, l["note"] = verify(psa, name, coded, ocr, declared_cert(item))
        if c and l["status"] == "verified":
            same_card(l, l["_card"], c)

    for x in manual:
        l = {"platform": x.get("platform") or "Cardmarket", "title": "Offerta aggiunta a mano", "url": x["url"], "image": None,
             "price_eur": float(x["price"]), "ship_eur": float(x.get("ship") or 0), "country": x.get("country") or None,
             "seller": x.get("seller"), "feedback_pct": None, "feedback_n": None, "manual": True, "cert": str(x["cert"])}
        k = x.get("card") or {}
        if not all(isinstance(k.get(f), str) for f in ("id", "name", "set")) or not re.fullmatch(r"pi_\d+", k["id"]):
            continue  # senza carta scelta non c'e' nulla da confrontare
        l["_card"] = {"id": k["id"], "name": k["name"], "set": k["set"], "page_url": k.get("page"), "type": "card",
                      "number": k["name"].rsplit("#", 1)[-1]}
        l["_sure"], l["title"] = True, f"{k['name']} {k['set']}"
        c = check_declared(psa, name, l)
        if c:
            same_card(l, l["_card"], c)
        top.append(l)

    seen = {}
    for l in top:
        if l.get("cert") and l["status"] == "verified":
            seen.setdefault(l["cert"], []).append(l)
    for same in seen.values():
        if len({(l["platform"], l["seller"]) for l in same}) > 1:
            for l in same:
                l["status"], l["note"] = "mismatch", "Lo stesso seriale è in vendita da venditori diversi"

    cards = {}
    for l in top:
        c = l.pop("_card", None)
        l["sure"] = bool(l.pop("_sure", False))
        l.pop("_gain", None); l.pop("id", None)
        cid = c["id"] if c else "cert-" + str(l.get("cert"))
        if cid not in cards:
            value = None
            if c:
                try:
                    value = pi.value(cid)
                except ApiError as e:
                    warnings.append("PokeInvest: vendite non disponibili" + (" (serve la chiave o il limite è esaurito)" if e.status in (401, 403, 429) else ""))
            image = preview((value or {}).get("tcg"))
            value = in_eur(value, rates)
            cards[cid] = {"id": cid, "name": c["name"] if c else l["title"], "set": c["set"] if c else "",
                          "page": c["page_url"] if c else None, "image": image, "value": value, "listings": []}
        cards[cid]["listings"].append(l)
    before = Counter(ct.seen) if ct else Counter()
    extra = leads(pi, name, opt, rates, warnings, ct, psa)
    if ebay:
        for c in extra:
            c["asks"]["eBay"] = min((p for cid, p in ebay_asks if cid == c["id"]), default=None)
    if ct:
        stats["ct"] = {k: ct.seen[k] - before[k] for k in ("offerte", "gradate", "psa10", "altra lingua", "altra variante", "venditore senza garanzie", "prezzo non conveniente")}
    for c in extra:
        if c["id"] in cards:
            old = cards[c["id"]]
            old["listings"] += c["listings"]
            old["asks"], old["links"] = c["asks"], c["links"]
            old["value"], old["image"] = old["value"] or c["value"], old["image"] or c["image"]
        else:
            cards[c["id"]] = c
    if psa.reason and any(l.get("cert") and l["status"] == "unchecked" for c in cards.values() for l in c["listings"]):
        warnings.append(psa.reason)
    return {"pokemon": pid, "name": name, "cards": list(cards.values()), "stats": stats, "sources": ["eBay"] * bool(ebay) + ["CardTrader"] * bool(ct),
            "warnings": list(dict.fromkeys(warnings))}


# ---------- salvataggio nel branch data ----------
class Store:
    def __init__(self, repo, token):
        self.api, self.h = f"https://api.github.com/repos/{repo}", {"Authorization": "Bearer " + token,
                                                                  "Accept": "application/vnd.github+json"}

    def ensure_branch(self):
        try:
            http(self.api + "/git/ref/heads/data", self.h)
        except ApiError as e:
            if e.status != 404:
                raise
            sha = os.environ["GITHUB_SHA"]
            try:
                http(self.api + "/git/refs", self.h, json.dumps({"ref": "refs/heads/data", "sha": sha}).encode(), "POST")
            except ApiError as e2:
                if e2.status != 422:
                    raise

    def read(self, path):
        try:
            r = http(f"{self.api}/contents/{path}?ref=data", self.h)
            return json.loads(base64.b64decode(r["content"])), r["sha"]
        except ApiError as e:
            if e.status == 404:
                return None, None
            raise

    def write(self, path, make):
        for i in range(6):
            old, sha = self.read(path)
            body = json.dumps(make(old), ensure_ascii=False, separators=(",", ":")).encode()
            msg = {"message": f"update {path}", "branch": "data", "content": base64.b64encode(body).decode()}
            try:
                return http(f"{self.api}/contents/{path}", self.h, json.dumps({**msg, **({"sha": sha} if sha else {})}).encode(), "PUT")
            except ApiError as e:
                if e.status not in (409, 422) or i == 5:
                    raise
                time.sleep(1 + i)


def options(raw):
    o = json.loads(raw or "{}")
    ok = {"EBAY_IT", "EBAY_DE", "EBAY_FR", "EBAY_ES", "EBAY_GB", "EBAY_US"}
    return {"markets": [m for m in o.get("markets", []) if m in ok] or ["EBAY_IT", "EBAY_DE", "EBAY_US"],
            "country": o.get("country") if re.fullmatch(r"[A-Z]{2}", o.get("country") or "") else "CH",
            "min_price": max(1, int(o.get("min_price", 40))), "min_value": max(1, float(o.get("min_value", 200))),
            "min_discount": min(90, max(0, float(o.get("min_discount", 20)))), "min_pct": float(o.get("min_pct", 99)),
            "min_n": int(o.get("min_n", 100)), "max_checks": min(30, max(1, int(o.get("max_checks", 8))))}


def main():
    env = os.environ
    req = env["REQUEST_ID"]
    if not re.fullmatch(r"[a-z0-9-]{6,40}", req):
        sys.exit("request_id non valido")
    names = {p[0]: p[1] for p in json.load(open(os.path.join(HERE, "..", "pokemon.json"), encoding="utf8"))}
    ids = [i for i in dict.fromkeys(int(x) for x in env["POKEMON"].split(",") if x.strip().isdigit()) if i in names]
    opt, manual = options(env.get("OPTIONS")), json.loads(env.get("MANUAL") or "{}")
    store = Store(env["GITHUB_REPOSITORY"], env["GITHUB_TOKEN"])
    store.ensure_branch()
    psa, pi, rates, ebay, boot = Psa(env.get("PSA_API_KEY"), env.get("PSA_CONFIG")), PokeInvest(env.get("POKEINVEST_KEY")), ecb_rates(), None, None
    if env.get("EBAY_CLIENT_ID") and env.get("EBAY_CLIENT_SECRET"):
        try:
            ebay = Ebay(env["EBAY_CLIENT_ID"], env["EBAY_CLIENT_SECRET"])
        except ApiError as e:
            boot = f"Accesso eBay rifiutato (HTTP {e.status}): controlla le chiavi"
    try:
        pi.saved = json.load(open("prices.json"))
    except (OSError, ValueError):
        pass
    ct = None
    if env.get("CARDTRADER_TOKEN"):
        try:
            ct = CardTrader(env["CARDTRADER_TOKEN"].strip(), "ct-index.json")
        except (ApiError, StopIteration) as e:
            boot = " · ".join(filter(None, [boot, f"CardTrader non raggiungibile ({e if isinstance(e, StopIteration) else 'HTTP ' + str(e.status)}): controlla CARDTRADER_TOKEN"]))
    failed = 0
    for pid in ids:
        try:
            res = scan(pid, names[pid], opt, manual.get(str(pid), []), ebay, psa, pi, rates, ct)
        except Exception as e:
            failed += 1
            print(f"::error::{names[pid]}: {type(e).__name__}: {e}")
            res = {"pokemon": pid, "name": names[pid], "error": "Ricerca interrotta da un errore, dettagli nel log di GitHub Actions"}
        if boot:
            res.setdefault("warnings", []).append(boot)
        res.update(chf=rates.get("CHF"), request_id=req, scanned_at=datetime.now(timezone.utc).isoformat(timespec="seconds"))
        store.write(f"results/{pid}.json", lambda _: res)
        json.dump(pi.saved, open("prices.json", "w"))
    if ct:
        print("CardTrader:", dict(ct.seen))
    print("Richieste PokeInvest per i valori:", pi.calls)
    print("Richieste PSA usate:", psa.calls)
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()
