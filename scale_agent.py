"""ArcaZoo: Odoo -> Штрих-Принт tarozi agenti.

Kassa kompyuterida (Windows) ishlaydi. Har N daqiqada Odoo'dan vaznli
tovarlarni oladi, oldingi yuklangan holat bilan solishtiradi va faqat
o'zgarganlarini Штрих-М «Драйвер весов» (COM obyekt AddIn.DrvLP) orqali
taroziga yozadi.

Ishga tushirish:
    scale_agent.exe --test        # Odoo va tarozi bilan aloqani tekshirish
    scale_agent.exe --dry-run     # nima yuklanishini ko'rsatadi, yozmaydi
    scale_agent.exe --once        # bir marta yuklab, chiqadi
    scale_agent.exe --full        # hamma tovarni qaytadan yuklaydi
    scale_agent.exe               # doimiy ishlaydi (har interval daqiqada)
"""
import argparse
import configparser
import hashlib
import json
import logging
import os
import sys
import time
import urllib.request
from logging.handlers import RotatingFileHandler

BASE_DIR = os.path.dirname(os.path.abspath(sys.executable if getattr(sys, "frozen", False) else __file__))
CONFIG_PATH = os.path.join(BASE_DIR, "config.ini")
STATE_PATH = os.path.join(BASE_DIR, "state.json")
LOG_PATH = os.path.join(BASE_DIR, "scale_agent.log")

log = logging.getLogger("scale_agent")


# ---------------------------------------------------------------- config
def load_config():
    cfg = configparser.ConfigParser()
    if not cfg.read(CONFIG_PATH, encoding="utf-8"):
        sys.exit(f"config.ini topilmadi: {CONFIG_PATH}")
    return cfg


def setup_logging():
    log.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    fh = RotatingFileHandler(LOG_PATH, maxBytes=2_000_000, backupCount=3, encoding="utf-8")
    fh.setFormatter(fmt)
    log.addHandler(fh)
    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    log.addHandler(sh)


# ---------------------------------------------------------------- odoo
class Odoo:
    def __init__(self, url, db, login, api_key, timeout=60):
        self.url = url.rstrip("/") + "/jsonrpc"
        self.db, self.login, self.key, self.timeout = db, login, api_key, timeout
        self.uid = None

    def _call(self, service, method, *args):
        payload = json.dumps({"jsonrpc": "2.0", "method": "call",
                              "params": {"service": service, "method": method, "args": args},
                              "id": int(time.time())}).encode()
        req = urllib.request.Request(self.url, data=payload, headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as r:
            res = json.loads(r.read().decode())
        if res.get("error"):
            err = res["error"]
            raise RuntimeError(err.get("data", {}).get("message") or err.get("message"))
        return res["result"]

    def authenticate(self):
        self.uid = self._call("common", "login", self.db, self.login, self.key)
        if not self.uid:
            raise RuntimeError("Odoo: login yoki API kalit noto'g'ri")
        return self.uid

    def search_read(self, model, domain, fields):
        if not self.uid:
            self.authenticate()
        return self._call("object", "execute_kw", self.db, self.uid, self.key,
                          model, "search_read", [domain], {"fields": fields, "context": {"active_test": True}})


def fetch_products(odoo):
    rows = odoo.search_read(
        "product.product",
        [["to_weight", "=", True], ["available_in_pos", "=", True], ["default_code", "!=", False]],
        ["default_code", "name", "lst_price"],
    )
    items = {}
    for r in rows:
        code = (r["default_code"] or "").strip()
        if not code.isdigit():
            log.warning("Kod raqam emas, o'tkazib yuborildi: %r %s", code, r["name"])
            continue
        items[code] = {"code": int(code), "name": (r["name"] or "").strip(), "price": round(r["lst_price"] or 0)}
    return items


# ---------------------------------------------------------------- scale
def split_name(name, n):
    """Nomni ikki qatorga, iloji bo'lsa so'zlar orasidan bo'ladi."""
    name = " ".join(name.split())
    if len(name) <= n:
        return name, ""
    cut = name.rfind(" ", 0, n + 1)
    if cut < n // 2:
        cut = n
    return name[:cut].rstrip(), name[cut:].strip()[:n]


class Scale:
    """Штрих-М «Драйвер весов» (AddIn.DrvLP) ustidan yupqa qatlam."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.drv = None

    def _check(self, what):
        rc = self.drv.ResultCode
        if rc != 0:
            raise RuntimeError(f"Tarozi ({what}): {rc} {self.drv.ResultCodeDescription}")

    def connect(self):
        import win32com.client  # pywin32
        self.drv = win32com.client.Dispatch("AddIn.DrvLP")
        s = self.cfg
        if s.get("password"):
            self.drv.Password = int(s["password"])
        # Ulanish sozlamalari bo'sh qoldirilsa, drayverning o'z sozlamasi
        # («Тест драйвера весов» dasturida saqlangan) ishlatiladi.
        if s.get("remote_host"):
            self.drv.RemoteHost = s["remote_host"]
        if s.get("port_number"):
            self.drv.PortNumber = int(s["port_number"])
        if s.get("baud_rate"):
            self.drv.BaudRate = int(s["baud_rate"])
        if s.get("timeout"):
            self.drv.Timeout = int(s["timeout"])
        self.drv.Connect()
        self._check("ulanish")

    def disconnect(self):
        if self.drv is not None:
            try:
                self.drv.Disconnect()
            except Exception:
                pass
            self.drv = None

    def read_plu(self, plu):
        self.drv.PLUNumber = plu
        self.drv.GetPLUDataEx()
        if self.drv.ResultCode == 140:  # bo'sh PLU
            return None
        self._check(f"PLU {plu} o'qish")
        return {"plu": plu, "code": self.drv.ItemCode, "name": self.drv.NameFirst, "price": self.drv.Price}

    def write_plu(self, plu, item, name_len, group_code, shelf_life):
        first, second = split_name(item["name"], name_len)
        self.drv.PLUNumber = plu
        self.drv.ItemCode = item["code"]
        self.drv.NameFirst = first
        self.drv.NameSecond = second
        self.drv.Price = item["price"]
        self.drv.GroupCode = group_code
        self.drv.ShelfLife = shelf_life
        self.drv.SetPLUDataEx()
        self._check(f"PLU {plu} yozish")


# ---------------------------------------------------------------- sync
def item_hash(item):
    return hashlib.sha1(json.dumps(item, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


def load_state():
    if os.path.exists(STATE_PATH):
        with open(STATE_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {"items": {}}


def save_state(state):
    tmp = STATE_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1)
    os.replace(tmp, STATE_PATH)


def plu_for(code, s, state):
    """PLU raqami.

    plu_mode = code : PLU = 1C kodi (sotuvchi tarozida kodni teradi).
    plu_mode = seq  : tarozi xotirasi kichik bo'lsa, 1 dan boshlab ketma-ket
                      raqam beriladi va state.json da eslab qolinadi.
    Ikkala holatda ham yorliqdagi shtrixkod 1C kodidan (ItemCode) olinadi.
    """
    if s.get("plu_mode", "code") == "code":
        return int(code)
    plus = state.setdefault("plu", {})
    if code not in plus:
        used = set(plus.values())
        n = 1
        while n in used:
            n += 1
        if n > int(s.get("plu_max", "4000")):
            raise RuntimeError("Tarozi xotirasida bo'sh PLU qolmadi")
        plus[code] = n
    return plus[code]


def sync(cfg, dry_run=False, full=False):
    o, s = cfg["odoo"], cfg["scale"]
    odoo = Odoo(o["url"], o["db"], o["login"], o["api_key"])
    items = fetch_products(odoo)
    state = load_state()
    done = {} if full else state.get("items", {})

    changed = [c for c, it in items.items() if done.get(c) != item_hash(it)]
    removed = [c for c in done if c not in items]
    log.info("Odoo: %d vaznli tovar, yuklanadigani: %d, Odoo'da yo'qolgani: %d",
             len(items), len(changed), len(removed))
    if removed:
        log.info("Odoo'da yo'q (taroziga tegilmadi): %s", ", ".join(sorted(removed)[:50]))
    if not changed:
        return 0
    if dry_run:
        for c in sorted(changed, key=int)[:100]:
            it = items[c]
            log.info("[dry-run] PLU %s  kod %s  %s  %s so'm", plu_for(c, s, state), it["code"], it["name"][:40], it["price"])
        return len(changed)

    scale = Scale(s)
    ok = 0
    try:
        scale.connect()
        for c in sorted(changed, key=int):
            it = items[c]
            try:
                scale.write_plu(plu_for(c, s, state), it, int(s.get("name_length", "28")),
                                int(s.get("group_code", "0")), int(s.get("shelf_life", "0")))
                done[c] = item_hash(it)
                ok += 1
            except Exception as e:  # bitta tovar xatosi qolganlarini to'xtatmasin
                log.error("%s: %s", c, e)
    finally:
        scale.disconnect()
        state["items"] = done
        state["last_sync"] = time.strftime("%Y-%m-%d %H:%M:%S")
        save_state(state)
    log.info("Taroziga yozildi: %d / %d", ok, len(changed))
    return ok


def test(cfg):
    o, s = cfg["odoo"], cfg["scale"]
    odoo = Odoo(o["url"], o["db"], o["login"], o["api_key"])
    uid = odoo.authenticate()
    items = fetch_products(odoo)
    log.info("Odoo OK (uid %s): %d vaznli tovar", uid, len(items))
    scale = Scale(s)
    try:
        scale.connect()
        log.info("Tarozi OK: ulandi")
        for plu in [int(x) for x in s.get("test_plu", "1").split(",") if x.strip()]:
            log.info("PLU %s: %s", plu, scale.read_plu(plu) or "bo'sh")
    finally:
        scale.disconnect()


def main():
    ap = argparse.ArgumentParser(description="ArcaZoo Odoo -> Штрих-Принт")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--full", action="store_true")
    a = ap.parse_args()
    setup_logging()
    cfg = load_config()
    if a.test:
        return test(cfg)
    if a.dry_run or a.once or a.full:
        return sync(cfg, dry_run=a.dry_run, full=a.full)
    interval = int(cfg["agent"].get("interval_minutes", "10")) * 60
    log.info("Agent ishga tushdi, interval %d daqiqa", interval // 60)
    while True:
        try:
            sync(cfg)
        except Exception as e:
            log.error("Sinxronlash xatosi: %s", e)
        time.sleep(interval)


if __name__ == "__main__":
    main()
