#!/usr/bin/env python3
"""سودا — تولید و ارسال پست روزانهٔ تلگرام (پیش‌بازار / جمع‌بندی)

usage:
  sooda_post.py morning --preview   -> فقط پیش‌نمایش می‌سازد (preview.png)
  sooda_post.py closing --preview
  sooda_post.py morning             -> تصویر + کپشن را به کانال می‌فرستد

env:
  TELEGRAM_BOT_TOKEN   توکن ربات (الزامی برای ارسال)
  TELEGRAM_CHAT        @username کانال یا -100... (الزامی برای ارسال)
"""
import json
import re
import sys
import urllib.request
from pathlib import Path

TGJU_URL = "https://www.tgju.org/profile/bourse"
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/126.0 Safari/537.36"}

# نگاشت شناسهٔ tgju -> کلید ما
WANTED = {
    "gc30": ("bourse", "شاخص کل بورس", "index"),
    "price_dollar_rl": ("dollar", "دلار", "dollar"),
    "ons": ("gold", "انس طلا", "gold"),
    "oil_brent": ("oil", "نفت برنت", "oil"),
}


def fa_digits(s: str) -> str:
    s = s.strip().rstrip("%٪")
    return s.translate(str.maketrans("0123456789,.", "۰۱۲۳۴۵۶۷۸۹٬٫"))


def fetch_tgju() -> dict:
    """دادهٔ بازار را از نوار پایین صفحهٔ tgju می‌خواند (بدون نیاز به API key)."""
    req = urllib.request.Request(TGJU_URL, headers=UA)
    html = urllib.request.urlopen(req, timeout=25).read().decode("utf-8", "ignore")
    out = {}
    for m in re.finditer(
        r'id="l-([a-z0-9_]+)"[^>]*>\s*<strong>([^<]+)</strong>.*?'
        r'info-price">([^<]+)<.*?info-change">\(([^)]+)\)',
        html, re.S,
    ):
        key, name, price, chg = m.group(1), m.group(2), m.group(3).strip(), m.group(4).strip()
        if key in WANTED:
            out[WANTED[key][0]] = {
                "name": name.strip(),
                "price": price,
                "chg": chg,
                "dir": "down" if any(c in chg for c in "-−") else "up",
            }
    missing = [k for k in WANTED.values() if k[0] not in out]
    if missing:
        raise RuntimeError(f"tgju: داده ناقص: {missing}")
    return out


def gregorian_to_jalali(gy: int, gm: int, gd: int):
    """تبدیل میلادی به جلالی (الگوریتم استاندارد)."""
    g_d_m = [0, 31, 59, 90, 120, 151, 181, 212, 243, 273, 304, 334]
    gy2 = gy - 1600
    gm2 = gm - 1
    gd2 = gd - 1
    g_day_no = 365 * gy2 + (gy2 + 3) // 4 - (gy2 + 99) // 100 + (gy2 + 399) // 400
    g_day_no += g_d_m[gm2] + gd2
    if gm2 > 1 and ((gy % 4 == 0 and gy % 100 != 0) or gy % 400 == 0):
        g_day_no += 1
    j_day_no = g_day_no - 79
    j_np = j_day_no // 12053
    j_day_no %= 12053
    jy = 979 + 33 * j_np + 4 * (j_day_no // 1461)
    j_day_no %= 1461
    if j_day_no >= 366:
        jy += (j_day_no - 1) // 365
        j_day_no = (j_day_no - 1) % 365
    if j_day_no < 186:
        jm = 1 + j_day_no // 31
        jd = 1 + j_day_no % 31
    else:
        jm = 7 + (j_day_no - 186) // 30
        jd = 1 + (j_day_no - 186) % 30
    return jy, jm, jd


def fetch_shakhesban(limit: int = 100) -> list:
    """۱۰۰ سهم برتر شاخصبان: نماد، نام، قیمت پایانی، درصد تغییر، حجم، ارزش."""
    import re as _re
    url = "https://www.shakhesban.com/markets/stock"
    req = urllib.request.Request(url, headers=UA)
    html = urllib.request.urlopen(req, timeout=25).read().decode("utf-8", "ignore")
    rows = _re.findall(r'<tr[^>]*data-symbol="([^"]+)"[^>]*>(.*?)</tr>', html, _re.S)
    out = []
    for sym, body in rows:
        tds = _re.findall(r'<td[^>]*>(.*?)</td>', body, _re.S)
        c = [_re.sub(r'<[^>]+>|<!-- -->|\xa0', '', t).strip() for t in tds]
        if len(c) < 15 or c[1] == "": continue
        try:
            pct = float(c[9].replace(",", ""))
            last = float(c[4].replace(",", ""))
        except ValueError:
            continue
        if abs(pct) > 25:   # حذف تازه‌واری‌ها و نمادهای پایه (جهش غیرعادی مثل IPO)
            continue
        out.append({
            "sym": sym, "name": c[1], "last": c[4],
            "pct": pct, "vol": c[11], "val": c[12],
        })
    if len(out) < 10:
        raise RuntimeError(f"shakhesban: داده ناقص ({len(out)} سهم)")
    return out


def build_data(mode: str, data: dict) -> dict:
    """دیتای قالب + متن پست را می‌سازد."""
    import datetime
    today = datetime.date.today()
    jy, jm, jd = gregorian_to_jalali(today.year, today.month, today.day)
    weekday = ["دوشنبه", "سه‌شنبه", "چهارشنبه", "پنجشنبه", "جمعه", "شنبه", "یکشنبه"][today.weekday()]
    months = ["فروردین", "اردیبهشت", "خرداد", "تیر", "مرداد", "شهریور", "مهر", "آبان", "آذر", "دی", "بهمن", "اسفند"]
    date_txt = f"{weekday} {fa_digits(str(jd))} {months[jm-1]} {fa_digits(str(jy))}"

    b, d, g, o = data["bourse"], data["dollar"], data["gold"], data["oil"]

    def short(txt):  # گرد کردن عدد بزرگ برای متن
        try:
            v = float(txt.replace(",", ""))
            return fa_digits(f"{v/1e6:.1f}") + " میلیون"
        except Exception:
            return fa_digits(txt)

    kpis = [
        {"label": "شاخص کل", "icon": "index", "value": fa_digits(b["price"]), "chg": fa_digits(b["chg"]) + "٪", "dir": b["dir"]},
        {"label": "دلار", "icon": "dollar", "value": fa_digits(d["price"]), "chg": fa_digits(d["chg"]) + "٪", "dir": d["dir"]},
        {"label": "انس طلا", "icon": "gold", "value": fa_digits(g["price"]), "chg": fa_digits(g["chg"]) + "٪", "dir": g["dir"]},
        {"label": "نفت برنت", "icon": "oil", "value": fa_digits(o["price"]), "chg": fa_digits(o["chg"]) + "٪", "dir": o["dir"]},
    ]

    if mode == "morning":
        # جملات داده‌محور و محتاط — بدون ادعای پیش‌بینی قطعی
        parts = []
        if d["dir"] == "up":
            parts.append(f"دلار با <em>{fa_digits(d['chg'])}٪</em> رشد روبرو بوده")
        else:
            parts.append(f"دلار <em>{fa_digits(d['chg'])}٪</em> عقب نشسته")
        parts.append(f"و انس طلا با تغییر <em>{fa_digits(g['chg'])}٪</em>")
        note = ("امروز بازار با این شرایط باز می‌شود: " + "، ".join(parts) +
                ". متن کامل تحلیل را در ویدئوی امروز دنبال کنید.")
        cta = "بازگشایی: ۹:۰۰"
    else:
        note = (f"شاخص کل امروز با تغییر <em>{fa_digits(b['chg'])}٪</em> بسته شد"
                f" — ارزش شاخص: <em>{short(b['price'])}</em> واحد. جزئیات و تحلیل کامل در ویدئوی جمع‌بندی.")
        cta = "ویدئو به‌زودی"

    # ---- نمادهای برتر روز از شاخصبان ----
    stocks = []
    try:
        all_stocks = fetch_shakhesban()
        top = sorted(all_stocks, key=lambda x: -x["pct"])[:5]
        worst = sorted(all_stocks, key=lambda x: x["pct"])[:3]
        day_word = "دیروز" if mode == "morning" else "امروز"
        stocks = {
            "day": day_word,
            "top": [{"sym": t["sym"], "name": t["name"], "pct": f"{t['pct']:+.2f}"} for t in top],
            "worst": [{"sym": t["sym"], "name": t["name"], "pct": f"{t['pct']:+.2f}"} for t in worst],
        }
    except Exception as e:
        print("shakhesban failed (پست بدون نمادها ادامه می‌یابد):", e)
        stocks = None

    return {
        "mode": mode, "date": date_txt, "kpis": kpis,
        "note": note, "cta": cta, "stocks": stocks,
    }


def render(data: dict, out_png: Path) -> None:
    """قالب را با Playwright رندر می‌کند (فونت‌ها و lens داخل فایل buildشده هست)."""
    from playwright.sync_api import sync_playwright
    template = Path(__file__).resolve().parent / "post-template.html"
    html = template.read_text(encoding="utf-8").replace("__DATA__", json.dumps(data, ensure_ascii=False))
    tmp = out_png.with_suffix(".render.html")
    tmp.write_text(html, encoding="utf-8")
    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
        page = browser.new_page(viewport={"width": 1280, "height": 720})
        page.goto(tmp.resolve().as_uri())
        page.wait_for_timeout(1200)
        page.screenshot(path=str(out_png))
        browser.close()
    tmp.unlink()


def caption(mode: str, data: dict) -> str:
    b, d, g, o = data["bourse"], data["dollar"], data["gold"], data["oil"]
    if mode == "morning":
        head = "☀️ گزارش پیش‌بازار سودا\nشاخص دیروز، دلار، طلا و نفت را ببینید و با اطلاعات وارد بازار شوید."
    else:
        head = "📊 جمع‌بندی بازار امروز سودا"
    lines = [head, ""]
    if DATA_EXTRA.get("stocks"):
        top = DATA_EXTRA["stocks"]["top"][:5]
        movers = " | ".join(f"{t['sym']} ({fa_digits(t['pct'])}٪)" for t in top)
        lines += [f"🚀 برترین‌های امروز: {movers}", ""]
    lines += [
        f"🔺 شاخص کل: {fa_digits(b['price'])} ({fa_digits(b['chg'])}٪)",
        f"💵 دلار: {fa_digits(d['price'])} ریالی ({fa_digits(d['chg'])}٪)",
        f"🥇 انس طلا: {fa_digits(g['price'])} دلار ({fa_digits(g['chg'])}٪)",
        f"🛢 نفت برنت: {fa_digits(o['price'])} دلار ({fa_digits(o['chg'])}٪)",
        "",
        "▶️ ویدئوی تحلیل کامل در یوتیوب و آپارات سودا",
        "🔔 عضو کانال بمانید تا گزارش‌ها را از دست ندهید",
        "",
        "#بورس #بورس_تهران #شاخص_کل #سودا",
    ]
    text = "\n".join(lines)
    return text[:1000]


DATA_EXTRA = {}


def send(png: Path, cap: str) -> dict:
    import os
    import requests
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    chat = os.environ["TELEGRAM_CHAT"]
    with open(png, "rb") as f:
        r = requests.post(
            f"https://api.telegram.org/bot{token}/sendPhoto",
            data={"chat_id": chat, "caption": cap},
            files={"photo": (png.name, f, "image/png")},
            timeout=60,
        )
    r.raise_for_status()
    return r.json()


def main() -> None:
    mode = sys.argv[1] if len(sys.argv) > 1 else "closing"
    preview = "--preview" in sys.argv
    data = fetch_tgju()
    d = build_data(mode, data)
    globals()["DATA_EXTRA"] = {"stocks": d.get("stocks")}
    png = Path(__file__).resolve().parent / f"preview-{mode}.png"
    render(d, png)
    print("rendered:", png)
    if preview:
        print("--- caption ---")
        print(caption(mode, data))
        return
    res = send(png, caption(mode, data))
    print("sent:", json.dumps(res, ensure_ascii=False)[:200])


if __name__ == "__main__":
    main()
