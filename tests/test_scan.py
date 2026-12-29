import io, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "scan"))
import scan as S

def card(i, name, num, set_, v): return {"id": i, "name": name, "number": num, "set": set_, "psa_10_usd": v, "type": "card", "page_url": "https://x/" + i}
# Risposte reali di PokeInvest (dicembre 2026), ridotte ai campi usati
ZARD = [card("base", "Charizard #4", "4", "Base Set", 34800), card("cel", "Charizard #4", "4", "Celebrations", 432),
        card("b2", "Charizard #4", "4", "Base Set 2", 53200), card("cgr", "Charizard [Reverse Holo] #4", "4", "Crystal Guardians", 60100),
        card("cg", "Charizard #4", "4", "Crystal Guardians", 26100), card("e40", "Charizard #40", "40", "Expedition", 3040),
        card("sh", "Charizard [Shadowless] #4", "4", "Base Set", None), card("1st", "Charizard [1st Edition] #4", "4", "Base Set", 343098)]
UMB = [card("evs", "Umbreon VMAX #215", "215", "Evolving Skies", 3329), card("tas", "Umbreon & Darkrai GX #215", "215", "Japanese Tag All Stars", 368)]
def m(cards, t, c=None):
    r, sure = S.match_card(cards, t, c); return (r and r["id"]), sure

def test_names():
    assert S.has_name("Mew ex 151 PSA 10", "Mew") and not S.has_name("Mewtwo PSA 10", "Mew")
    assert not S.has_name("Porygon-Z PSA 10", "Porygon") and S.has_name("Porygon-Z PSA 10", "Porygon-Z")
    assert S.has_name("Flabebe PSA 10", "Flabébé") and S.has_name("Farfetchd", "Farfetch’d")

def test_numbers():
    assert S.title_numbers("Umbreon VMAX 215/203 PSA 10")[0] == "215"
    assert S.title_numbers("Pikachu #025 PSA 10") [0] == "25"
    assert "GG44" in S.title_numbers("Mewtwo VSTAR GG44/GG70") and "SWSH262" in S.title_numbers("Charizard SWSH262 PSA 10")

def test_match():
    assert m(UMB, "Umbreon VMAX 215/203 Evolving Skies PSA 10") == ("evs", True)
    assert m(UMB, "Umbreon Darkrai GX 215/173 Tag All Stars Japanese PSA 10") == ("tas", True)
    assert m(ZARD, "1999 Pokemon Base Set Charizard 4/102 PSA 10")[0] == "base"
    assert m(ZARD, "1999 Pokemon Base Set 1st Edition Charizard 4/102 PSA 10")[0] == "1st"
    assert m(ZARD, "Charizard 4/130 Base Set 2 PSA 10")[0] == "b2"
    assert m(ZARD, "Charizard Reverse Holo 4/100 Crystal Guardians PSA 10")[0] == "cgr"
    assert m(ZARD, "Charizard 4/102 PSA 10") == (None, False)                       # set ignoto: niente valore
    assert m(ZARD, "Charizard 4/102 Base Set Celebrations PSA 10") == ("cel", False)  # dubbio: il piu' basso
    assert m(ZARD, "Charizard 4/102 Base Set German PSA 10") == (None, False)

def test_match_cert_wins():
    c = {"Year": "2021", "Brand": "POKEMON CELEBRATIONS CLASSIC COLLECTION", "Subject": "CHARIZARD-HOLO", "CardNumber": "4", "Variety": ""}
    assert m(ZARD, "Charizard 4/102 Base Set PSA 10", c)[0] == "cel"
    c = {"Year": "1999", "Brand": "POKEMON GAME", "Subject": "CHARIZARD-HOLO", "CardNumber": "4", "Variety": "SHADOWLESS"}
    assert m(ZARD, "Charizard 4/102 PSA 10", c)[0] == "sh"

def test_filter():
    o = S.options("{}")
    l = lambda t, **k: {"title": t, "image": "x", "price_eur": 100, "feedback_pct": 99.8, "feedback_n": 500, **k}
    assert S.acceptable(l("Umbreon VMAX PSA 10 GEM MINT"), "Umbreon", o)
    assert S.acceptable(l("Umbreon VMAX PSA GEM MT 10"), "Umbreon", o)
    for t in ("Umbreon PSA 9", "Umbreon PSA 10 proxy", "Umbreon PSA 10?", "Umbreon CGC 10 not PSA 10", "Espeon PSA 10"):
        assert not S.acceptable(l(t), "Umbreon", o), t
    assert not S.acceptable(l("Umbreon PSA 10", feedback_n=3), "Umbreon", o)
    assert not S.acceptable(l("Umbreon PSA 10", feedback_pct=95), "Umbreon", o)

def slab(num, qr):
    import qrcode
    from PIL import Image, ImageDraw, ImageFont
    im = Image.new("RGB", (900, 1500), "#8a8f94"); d = ImageDraw.Draw(im)
    f = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 30)
    d.rectangle((80, 60, 820, 290), fill="white", outline="#b01020", width=8)
    d.text((110, 90), "2021 POKEMON EVOLVING SKIES", "black", f); d.text((110, 140), "UMBREON VMAX  #215", "black", f)
    d.text((600, 140), "GEM MT 10", "black", f); d.text((590, 230), num, "black", f)
    if qr: im.paste(qrcode.make(f"https://www.psacard.com/cert/{num}/", box_size=3, border=2).get_image().resize((110, 110)), (420, 172))
    b = io.BytesIO(); im.save(b, "JPEG", quality=85); return b.getvalue()

def test_photo():
    assert S.read_photo(slab("65821932", True)) == (["65821932"], [])
    assert "65821932" in S.read_photo(slab("65821932", False))[1]

class FakePsa(S.Psa):
    def __init__(self, db): self.db, self.exhausted, self.reason, self.calls = db, False, None, 0
    def lookup(self, n): return ("ok", self.db[n]) if n in self.db else ("missing", None)
OK = {"Year": "2021", "Brand": "POKEMON SWORD & SHIELD EVOLVING SKIES", "Subject": "FA/UMBREON VMAX", "CardNumber": "215", "Variety": "ALTERNATE ART SECRET",
      "CardGrade": "GEM MT 10", "GradeDescription": "", "TotalPopulation": 999}

def test_verify():
    p = FakePsa({"11111111": OK, "22222222": {**OK, "CardGrade": "MINT 9"}, "33333333": {**OK, "Subject": "PIKACHU"}})
    v = lambda *a: S.verify(p, "Umbreon", *a)[0]
    assert v(["11111111"], [], None) == "verified" and v([], ["99999999", "11111111"], None) == "verified"
    assert v(["22222222"], [], None) == v(["33333333"], [], None) == "mismatch"
    assert v(["44444444"], [], None) == "missing" and v([], ["44444444"], None) == "unreadable"
    assert v(["11111111"], [], "22222222") == "mismatch" and v([], [], "11111111") == "unreadable"

def test_scan_end_to_end(monkeypatch):
    def it(i, seller, price, title="Umbreon VMAX 215/203 Evolving Skies PSA 10"):
        return {"itemId": f"v1|{i}|0", "legacyItemId": str(i), "title": title, "itemWebUrl": f"https://www.ebay.it/itm/{i}?x=1",
                "image": {"imageUrl": f"https://i.ebayimg.com/{i}/s-l225.jpg"}, "price": {"value": str(price), "currency": "USD"},
                "shippingOptions": [{"shippingCost": {"value": "11", "currency": "USD"}}], "itemLocation": {"country": "US"},
                "seller": {"username": seller, "feedbackPercentage": "99.9", "feedbackScore": 4000}}
    class E:
        def search(self, *a): return [it(1, "a", 1100), it(2, "b", 1650), it(3, "c", 9000), it(4, "d", 1200)]
        def item(self, i, *a): return {"image": {"imageUrl": f"https://i.ebayimg.com/{i.split('|')[1]}/s-l225.jpg"}}
    class P:
        _s = {}
        def search(self, q): return UMB
        def value(self, i, days=14): return {"tcg": 246723, "sources": [["eBay", 57]], "n": 57, "median_usd": 3300, "low_usd": 2900, "high_usd": 3700, "from": "2026-10-01", "to": "2026-12-20"}
    nums = {"1": "11111111", "2": "55555555", "4": "11111111"}
    monkeypatch.setattr(S, "photo_certs", lambda u: ([nums[u[0].split("/")[3]]], []))
    k = {"id": "pi_12081", "name": "Umbreon VMAX #215", "set": "Evolving Skies", "page": None}
    monkeypatch.setitem(UMB[0], "id", "pi_12081")
    man = [{"url": "https://www.cardmarket.com/x", "price": 900, "seller": "z", "cert": "66666666", "card": k},
           {"url": "https://www.cardmarket.com/y", "price": 900, "seller": "z", "cert": "77777777", "card": k},
           {"url": "https://www.cardmarket.com/z", "price": 900, "seller": "z", "cert": "66666666"}]
    psa = FakePsa({"11111111": OK, "66666666": OK, "77777777": {**OK, "CardNumber": "95"}})
    r = S.scan(197, "Umbreon", {**S.options("{}"), "markets": ["EBAY_IT"]}, man, E(), psa, P(), {"EUR": 1, "USD": 1.1})
    assert r["stats"] == {"found": 4, "passed": 4, "matched": 4, "deals": 3} and [len(c["listings"]) for c in r["cards"]] == [5, 0]
    assert r["cards"][0]["asks"] == {"eBay": 1000} and r["cards"][1]["asks"] == {"eBay": None}
    ls = {l["url"]: l["status"] for l in r["cards"][0]["listings"]}
    assert ls == {"https://www.ebay.it/itm/1": "mismatch", "https://www.ebay.it/itm/4": "mismatch",  # stesso seriale, due venditori
                  "https://www.ebay.it/itm/2": "missing", "https://www.cardmarket.com/x": "verified",
                  "https://www.cardmarket.com/y": "mismatch"}  # seriale di un'altra carta; senza carta scelta: ignorata
    assert "ALTERNATE ART" not in str(r) and "FA/UMBREON" not in str(r)  # nessun dato PSA nei risultati
    assert r["cards"][0]["value"]["median_eur"] == 3000 and r["cards"][0]["listings"][0]["price_eur"] == 1000

def test_sales_window(monkeypatch):
    seen = []
    monkeypatch.setattr(S, "http", lambda u, h=None: seen.append(u) or {"sales": [
        {"price_usd": 10, "date": "2026-12-01"}, {"price_usd": 20, "date": "2026-11-01"}, {"price_usd": 999, "date": "2026-11-02", "outlier": True}]})
    v = S.PokeInvest("k").value("pi_1")
    assert "days=90" in seen[0] and "limit=100" in seen[0] and v["n"] == 2 and v["median_usd"] == 15

def test_scan_without_ebay():
    val = {"evs": 3300, "tas": 440, "dear": None}
    class P:
        _s = {}
        def search(self, q): return UMB + [card("dear", "Umbreon #86", "86", "Undaunted", 66000), card("cheap", "Umbreon #1", "1", "Neo", 90), card("x", "Espeon #1", "1", "Neo", 900)]
        def value(self, i, days=14): return {"tcg": 7, "n": 3, "median_usd": val[i], "low_usd": val[i], "high_usd": val[i], "sources": [["Goldin", 3]]}
    r = S.scan(197, "Umbreon", S.options("{}"), [], None, FakePsa({}), P(), {"EUR": 1, "USD": 1.1})
    assert r["sources"] == [] and [(c["id"], c["value"]["median_eur"], c["asks"]) for c in r["cards"]] == [("evs", 3000, {}), ("tas", 400, {})]
    assert r["cards"][0]["value"]["sources"] == [["Goldin", 3]] and r["cards"][0]["image"].endswith("/7_in_400x400.jpg")

def test_deal():
    o = S.options("{}")
    assert S.is_deal(800, 1000, o) and not S.is_deal(810, 1000, o) and not S.is_deal(50, 150, o)

CFG = {"url": "https://api.collectors.com/x/{cert}", "number": "a.num", "valid": "a.ok", "subject": "a.who.0.n", "card_number": "a.no", "set": "a.series", "grade": "g"}
ANSWER = {"a": {"num": "065821932", "ok": True, "who": [{"n": "FA/UMBREON VMAX"}], "no": 215, "series": "POKEMON EVOLVING SKIES"}, "g": 10}

def test_psa_client(monkeypatch):
    calls = []
    def fake(url, h=None, **k):
        calls.append((url, h))
        if url.endswith("65821932"): return ANSWER
        raise S.ApiError(int(url[-3:]), "")
    monkeypatch.setattr(S, "http", fake)
    new = lambda **k: S.Psa("key", S.json.dumps({**CFG, **k}))
    p = new()
    assert p.lookup("10000404") == ("unavailable", None)            # 404 prima di una risposta valida: indirizzo dubbio
    st, c = p.lookup("65821932")
    assert st == "ok" and S.is_ten(c) and S.has_name(c["Subject"], "Umbreon") and S.match_card([UMB[0]], "Evolving Skies", c)[0]
    assert calls[-1][1] == {"x-api-key": "key"} and p.lookup("20000404") == ("missing", None)
    n = len(calls); p.lookup("65821932"); assert len(calls) == n
    assert p.lookup("10000429")[0] == "unavailable" and p.exhausted and "Limite" in p.reason
    p = new(grade="sbagliato"); assert p.lookup("65821932") == ("unavailable", None) and "campi" in p.reason
    p = new(valid="a.assente"); assert p.lookup("65821932") == ("missing", None)
    p = new(subject="a.who.3.n"); assert p.lookup("65821932") == ("unavailable", None)
    p = new(number="a.no"); assert p.lookup("65821932") == ("unavailable", None)
    for key, cfg in ((None, None), ("k", ""), ("k", "[]"), ("k", "{x"), ("k", S.json.dumps({**CFG, "url": "https://evil.test/{cert}"}))):
        q = S.Psa(key, cfg); assert q.exhausted and q.reason and q.lookup("65821932") == ("unavailable", None)

def ct(**k):
    return {"graded": True, "description": "PSA 10 cert 65821932", "bundle_size": 1, "price": {"cents": 110000, "currency": "USD"},
            "properties_hash": {"pokemon_language": "en", "first_edition": False}, "user": {"username": "shop", "country_code": "IT", "user_type": "professional", "can_sell_via_hub": True}, **k}

def test_cardtrader_listing():
    c, r = UMB[0], {"EUR": 1, "USD": 1.1}
    l = S.ct_listing(ct(), 9, c, r)
    assert (l["price_eur"], l["cert"], l["url"]) == (1000, "65821932", "https://www.cardtrader.com/it/cards/9") and "professionale" in l["trust"]
    for bad in (ct(graded=False), ct(description="PSA 9"), ct(description="CGC 10"), ct(description="gradata"), ct(bundle_size=2),
                ct(properties_hash={"pokemon_language": "it"}), ct(properties_hash={"pokemon_language": "en", "first_edition": True}),
                ct(user={"username": "x", "user_type": "normal", "can_sell_via_hub": False})):
        assert S.ct_listing(bad, 9, c, r) is None, bad
    assert S.ct_listing(ct(), 9, UMB[1], r) is None and S.ct_listing(ct(properties_hash={"pokemon_language": "jp"}), 9, UMB[1], r)

def test_scan_with_cardtrader(tmp_path, monkeypatch):
    seen = []
    def fake(url, h=None, **k):
        seen.append(url)
        if url.endswith("games"): return {"array": [{"id": 1, "name": "Magic"}, {"id": 5, "name": "Pokémon"}]}
        if url.endswith("expansions"): return [{"id": 7, "game_id": 5}, {"id": 8, "game_id": 1}]
        if "blueprints" in url: return [{"id": 9, "tcg_player_id": 246723}, {"id": 10, "tcg_player_id": None}]
        return {"9": [ct(), ct(price={"cents": 320000, "currency": "USD"}), ct(description="PSA 10", price={"cents": 120000, "currency": "EUR"})]}
    monkeypatch.setattr(S, "http", fake); monkeypatch.setattr(S.time, "sleep", lambda x: None)
    class P:
        _s = {}
        def search(self, q): return UMB[:1]
        def value(self, i, days=14): return {"tcg": 246723, "sources": [["eBay", 57]], "n": 57, "median_usd": 3300, "low_usd": 2900, "high_usd": 3700, "from": "2026-10-01", "to": "2026-12-20"}
    f = str(tmp_path / "i.json"); t = S.CardTrader("t", f); n = len(seen); S.CardTrader("t", f)
    assert len(seen) == n and t.index == {"246723": [9]} and not any("expansion_id=8" in u for u in seen)
    r = S.scan(197, "Umbreon", S.options("{}"), [], None, FakePsa({"65821932": OK}), P(), {"EUR": 1, "USD": 1.1}, t)
    assert r["cards"][0]["links"] == {"CardTrader": "https://www.cardtrader.com/it/cards/9"} and r["cards"][0]["asks"] == {"CardTrader": 1000}
    assert r["sources"] == ["CardTrader"] and r["cards"][0]["value"]["n"] == 57
    assert [(l["price_eur"], l["status"]) for l in r["cards"][0]["listings"]] == [(1000, "verified"), (1200, "unchecked")]

def test_values_are_reused(monkeypatch):
    n = []
    sale = {"price_usd": 10, "date": "2026-12-01", "platform": "ebay"}
    def fake(u, h=None):
        n.append(u)
        return {"tcgplayer_id": 1, "sales": [] if "old" in u and "days=90" in u else [sale, {**sale, "platform": "Goldin"}, {**sale, "platform": "eBay"}]}
    monkeypatch.setattr(S, "http", fake)
    p = S.PokeInvest("k", {"b": {"t": 0, "p": {}}})
    v = p.value("a"); p.value("a"); p.value("b"); o = p.value("old")
    assert len(n) == 4 == p.calls and v["sources"] == [("eBay", 2), ("Goldin", 1)] and o["old"] and o["n"] == 3 and "old" not in v

def test_pictures():
    t = S.CardTrader.__new__(S.CardTrader)
    t.pictures = {S.set_key("Miracle Crystal"): [["celebi", "4", "/uploads/a.jpg"], ["celebi", "9", "/uploads/b.jpg"], ["mew", "", "https://evil.test/x.jpg"]]}
    c = lambda n, num: {"id": "z", "name": n, "number": num, "set": "Japanese Miracle Crystal"}
    assert t.picture(c("Celebi [Gold Star] #4", "4")) == "https://www.cardtrader.com/uploads/a.jpg"
    assert t.picture(c("Celebi #7", "7")) is None and t.picture(c("Mew #1", "1")) is None and t.picture(c("Jirachi #6", "6")) is None
    class P:
        _s = {"q": [c("Mew [Glossy] #1", "1"), {**c("Mew #1", "1"), "id": "y"}]}
        def value(self, i, days=0): return {"tcg": 55}
    assert S.sibling_picture(P(), c("Mew [Glossy] #1", "1")).endswith("/55_in_400x400.jpg")

def test_page_points_to_current_files():
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
    import version
    html = open(os.path.join(version.ROOT, "index.html"), encoding="utf8").read()
    assert html.count("?v=") == 2 and version.stamped(html) == html, "esegui: python version.py"
