"""Bếp Calo v2 – tra calo, nhật ký ăn uống, tính nhu cầu, thực đơn 1 ngày / 7 ngày.
Chạy:  pip install flask  &&  python app.py   →  http://127.0.0.1:5000
"""
import json
import math
import os
import random
import re
import unicodedata
import urllib.error
import urllib.request
from flask import Flask, jsonify, request

app = Flask(__name__)

# (tên, khẩu phần, kcal, đạm, tinh bột, béo, nhóm)
def slugify(t):
    t = unicodedata.normalize("NFD", t.replace("đ", "d").replace("Đ", "D"))
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


_RAW = [
    ("Phở bò", "1 tô", 450, 22, 60, 13, "sang"), ("Bánh mì trứng", "1 ổ", 350, 13, 42, 14, "sang"),
    ("Xôi xéo", "1 phần", 400, 8, 70, 9, "sang"), ("Cháo thịt bằm", "1 tô", 280, 12, 42, 6, "sang"),
    ("Bún riêu", "1 tô", 420, 20, 55, 13, "sang"), ("Yến mạch sữa", "1 bát", 220, 9, 34, 5, "sang"),
    ("Trứng ốp la", "2 quả", 180, 12, 1, 14, "sang"), ("Bánh cuốn", "1 đĩa", 320, 12, 52, 7, "sang"),
    ("Hủ tiếu", "1 tô", 430, 20, 58, 12, "sang"), ("Bột chiên trứng", "1 đĩa", 480, 14, 55, 22, "sang"),
    ("Cơm trắng", "1 chén (150g)", 200, 4, 44, 0.4, "com"), ("Cơm gạo lứt", "1 chén (150g)", 170, 4, 36, 1.4, "com"),
    ("Thịt kho trứng", "1 phần", 300, 20, 6, 22, "man"), ("Cá kho", "1 khúc", 180, 22, 4, 8, "man"),
    ("Ức gà nướng", "100g", 165, 31, 0, 4, "man"), ("Bò xào rau", "1 đĩa", 250, 20, 10, 14, "man"),
    ("Đậu hũ sốt cà", "2 miếng", 160, 10, 8, 10, "man"), ("Tôm rim", "1 phần", 150, 20, 5, 5, "man"),
    ("Cá hồi áp chảo", "100g", 206, 22, 0, 13, "man"), ("Sườn xào chua ngọt", "1 phần", 330, 18, 14, 22, "man"),
    ("Rau muống xào tỏi", "1 đĩa", 90, 3, 6, 6, "rau"), ("Rau luộc", "1 đĩa", 45, 3, 8, 0.5, "rau"),
    ("Salad rau trộn", "1 đĩa", 80, 2, 8, 5, "rau"), ("Su su xào", "1 đĩa", 70, 2, 8, 4, "rau"),
    ("Canh rau cải", "1 bát", 40, 3, 5, 1, "canh"), ("Canh chua cá", "1 bát", 90, 10, 8, 2, "canh"),
    ("Canh bí đỏ", "1 bát", 70, 3, 12, 2, "canh"), ("Canh mồng tơi", "1 bát", 45, 3, 6, 1, "canh"),
    ("Bún chả", "1 phần", 600, 28, 65, 24, "mot_mon"), ("Bún thịt nướng", "1 tô", 550, 24, 70, 18, "mot_mon"),
    ("Cơm gà luộc", "1 đĩa", 550, 32, 70, 15, "mot_mon"), ("Gỏi cuốn", "2 cuốn", 140, 8, 20, 2, "mot_mon"),
    ("Mì Quảng", "1 tô", 520, 26, 68, 16, "mot_mon"), ("Cơm tấm sườn", "1 đĩa", 650, 28, 82, 22, "mot_mon"),
    ("Bún bò Huế", "1 tô", 510, 26, 62, 16, "mot_mon"),
    ("Chuối", "1 quả", 90, 1, 23, 0.3, "phu"), ("Táo", "1 quả", 95, 0.5, 25, 0.3, "phu"),
    ("Cam", "1 quả", 60, 1, 15, 0.2, "phu"), ("Đu đủ", "1 chén", 60, 1, 15, 0.3, "phu"),
    ("Sữa chua", "1 hũ", 100, 4, 17, 2, "phu"), ("Sữa tươi không đường", "1 hộp 180ml", 110, 6, 9, 6, "phu"),
    ("Hạnh nhân", "30g", 170, 6, 6, 15, "phu"), ("Khoai lang luộc", "1 củ nhỏ", 130, 2, 30, 0.2, "phu"),
]
FOODS = [dict(id=i, slug=slugify(r[0]), name=r[0], serving=r[1], kcal=r[2], protein=r[3], carb=r[4], fat=r[5], cat=r[6])
         for i, r in enumerate(_RAW)]
BY_CAT = {}
for f in FOODS:
    BY_CAT.setdefault(f["cat"], []).append(f)

MEALS = [
    ("Bữa sáng", 0.25, [["sang"], ["sang", "phu"], ["sang", "sang"]]),
    ("Bữa trưa", 0.35, [["com", "man", "rau"], ["com", "man", "canh"], ["mot_mon", "canh"],
                        ["mot_mon"], ["com", "man", "man", "rau"]]),
    ("Bữa phụ", 0.10, [["phu"], ["phu", "phu"]]),
    ("Bữa tối", 0.30, [["com", "man", "rau"], ["com", "man", "canh"], ["mot_mon", "rau"],
                       ["com", "man", "man", "canh"]]),
]
ACTIVITY = {"it": 1.2, "nhe": 1.375, "vua": 1.55, "nhieu": 1.725}


def build_meal(target, templates, used):
    best = None
    for _ in range(500):
        items = [random.choice(BY_CAT[c]) for c in random.choice(templates)]
        if len({i["id"] for i in items}) < len(items):
            continue
        if any(i["id"] in used and i["cat"] != "com" for i in items):
            continue
        portions = [random.choice([0.5, 0.75, 1, 1.25, 1.5, 2])] + [1] * (len(items) - 1)
        err = abs(sum(i["kcal"] * p for i, p in zip(items, portions)) - target)
        if best is None or err < best[0]:
            best = (err, items, portions)
    return best[1], best[2]


def gen_day(kcal, avoid=()):
    used, meals, total = set(avoid), [], 0
    for name, ratio, templates in MEALS:
        items, portions = build_meal(kcal * ratio, templates, used)
        used.update(i["id"] for i in items)
        rows = [dict(name=i["name"], unit=i["serving"], qty=p, kcal=round(i["kcal"] * p),
                     protein=round(i["protein"] * p), carb=round(i["carb"] * p),
                     fat=round(i["fat"] * p)) for i, p in zip(items, portions)]
        meals.append(dict(meal=name, items=rows, kcal=sum(r["kcal"] for r in rows)))
        total += meals[-1]["kcal"]
    return dict(meals=meals, total=total)


def parse_kcal():
    try:
        k = float(request.get_json(force=True)["kcal"])
    except (KeyError, ValueError, TypeError):
        return None, (jsonify(error="Vui lòng nhập mức calo mỗi ngày."), 400)
    if not 1000 <= k <= 5000:
        return None, (jsonify(error="Mức calo nên nằm trong khoảng 1000 – 5000."), 400)
    return k, None


@app.post("/api/needs")
def needs():
    d = request.get_json(force=True)
    try:
        w, h, a = float(d["weight"]), float(d["height"]), float(d["age"])
    except (KeyError, ValueError):
        return jsonify(error="Vui lòng nhập đủ cân nặng, chiều cao và tuổi."), 400
    if not (20 <= w <= 300 and 100 <= h <= 250 and 10 <= a <= 100):
        return jsonify(error="Giá trị nằm ngoài khoảng hợp lý."), 400
    bmr = 10 * w + 6.25 * h - 5 * a + (5 if d.get("sex") == "nam" else -161)
    tdee = bmr * ACTIVITY.get(d.get("activity"), 1.2)
    target = max(1200, tdee + {"giam": -500, "tang": 400}.get(d.get("goal"), 0))
    bmi = w / (h / 100) ** 2
    status = "Thiếu cân" if bmi < 18.5 else "Bình thường" if bmi < 23 else "Thừa cân" if bmi < 25 else "Béo phì"
    return jsonify(bmr=round(bmr), tdee=round(tdee), target=round(target), bmi=round(bmi, 1),
                   status=status, water=round(w * 0.033, 1),
                   protein=round(target * .2 / 4), carb=round(target * .5 / 4), fat=round(target * .3 / 9),
                   ideal=[round(18.5 * (h / 100) ** 2), round(22.9 * (h / 100) ** 2)])


WORKOUTS = [("Đi bộ nhanh (5–6 km/h)", 4.3, "🚶"), ("Chạy bộ (8 km/h)", 8.3, "🏃"),
            ("Đạp xe (16–19 km/h)", 6.8, "🚴"), ("Bơi lội", 6.0, "🏊"), ("Nhảy dây", 11.0, "🪢"),
            ("Aerobic", 6.5, "💃"), ("Cầu lông", 5.5, "🏸"), ("Nâng tạ", 3.5, "🏋️"),
            ("HIIT", 8.0, "🔥"), ("Leo cầu thang", 8.8, "🪜"), ("Yoga", 2.5, "🧘")]

PHOTO_PROMPT = ("Đây là ảnh bữa ăn. Hãy nhận diện từng món, ước tính khẩu phần nhìn thấy trong ảnh "
                "và giá trị dinh dưỡng. Chỉ trả về JSON, không thêm chữ nào khác, theo dạng: "
                '{"items":[{"name":"tên món tiếng Việt","serving":"khẩu phần ước tính","kcal":0,'
                '"protein":0,"carb":0,"fat":0}],"note":"lưu ý ngắn về độ chắc chắn"}. '
                "Nếu ảnh không có đồ ăn thì trả về items rỗng.")


KEY_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".apikey")


def get_key():
    try:
        with open(KEY_FILE, encoding="utf-8") as f:
            if f.read().strip():
                f.seek(0)
                return f.read().strip()
    except OSError:
        pass
    return os.environ.get("ANTHROPIC_API_KEY")


@app.get("/api/key")
def key_status():
    return jsonify(has=bool(get_key()))


@app.post("/api/key")
def key_save():
    k = str((request.get_json(force=True) or {}).get("key", "")).strip()
    if not k.startswith("sk-ant-") or len(k) < 20:
        return jsonify(error="Khóa không hợp lệ. Khóa của Anthropic bắt đầu bằng sk-ant-."), 400
    try:
        with open(KEY_FILE, "w", encoding="utf-8") as f:
            f.write(k)
        os.chmod(KEY_FILE, 0o600)
    except OSError:
        return jsonify(error="Không ghi được file khóa trên máy."), 500
    return jsonify(ok=True)


def ask_claude(b64):
    key = get_key()
    if not key:
        raise RuntimeError("Chưa có khóa API. Hãy dán khóa vào ô “Khóa API Claude” bên dưới.")
    body = json.dumps({
        "model": os.environ.get("CLAUDE_MODEL", "claude-sonnet-5-5"), "max_tokens": 1000,
        "messages": [{"role": "user", "content": [
            {"type": "image", "source": {"type": "base64", "media_type": "image/jpeg", "data": b64}},
            {"type": "text", "text": PHOTO_PROMPT}]}]}).encode()
    req = urllib.request.Request("https://api.anthropic.com/v1/messages", body, {
        "content-type": "application/json", "x-api-key": key, "anthropic-version": "2023-06-01"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = json.load(r)
    text = "".join(b.get("text", "") for b in data["content"])
    return json.loads(re.search(r"\{.*\}", text, re.S).group(0))


@app.post("/api/photo")
def photo():
    img = (request.get_json(force=True) or {}).get("image", "")
    if not img or len(img) > 7_000_000:
        return jsonify(error="Ảnh không hợp lệ hoặc quá lớn."), 400
    try:
        data = ask_claude(img)
    except RuntimeError as e:
        return jsonify(error=str(e)), 503
    except urllib.error.HTTPError as e:
        return jsonify(error=f"Dịch vụ nhận diện trả về lỗi {e.code}. Hãy kiểm tra khóa API."), 502
    except Exception:
        return jsonify(error="Không phân tích được ảnh, vui lòng thử lại."), 502
    items = []
    for it in (data.get("items") or [])[:12]:
        try:
            items.append(dict(name=str(it["name"])[:60], serving=str(it.get("serving", "1 phần"))[:40],
                              kcal=round(float(it["kcal"])), protein=round(float(it.get("protein", 0))),
                              carb=round(float(it.get("carb", 0))), fat=round(float(it.get("fat", 0)))))
        except (KeyError, ValueError, TypeError):
            continue
    return jsonify(items=items, note=str(data.get("note", ""))[:200])


@app.post("/api/workout")
def workout():
    d = request.get_json(force=True)
    try:
        kcal, w, days = float(d["kcal"]), float(d["weight"]), int(d.get("days", 1))
    except (KeyError, ValueError, TypeError):
        return jsonify(error="Vui lòng nhập calo cần đốt và cân nặng."), 400
    if not (10 <= kcal <= 5000 and 20 <= w <= 300 and 1 <= days <= 7):
        return jsonify(error="Giá trị nằm ngoài khoảng hợp lý."), 400
    items = []
    for name, met, icon in WORKOUTS:
        minutes = kcal / (met * 3.5 * w / 200)
        items.append(dict(name=name, icon=icon, minutes=math.ceil(minutes), per_day=math.ceil(minutes / days)))
    warn = "Mức đốt mỗi ngày khá cao, hãy chia thành nhiều ngày hơn." if kcal / days > 1000 else ""
    return jsonify(items=items, kcal=round(kcal), per_day_kcal=round(kcal / days),
                   fat_g=round(kcal / 7.7), warn=warn)


@app.get("/api/foods")
def foods():
    return jsonify(FOODS)


@app.post("/api/menu")
def menu():
    k, err = parse_kcal()
    if err:
        return err
    return jsonify(days=[gen_day(k)], target=round(k))


@app.post("/api/week")
def week():
    k, err = parse_kcal()
    if err:
        return err
    return jsonify(days=[gen_day(k) for _ in range(7)], target=round(k))


PAGE = r"""<!doctype html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Bếp Calo</title>
<link href="https://fonts.googleapis.com/css2?family=Be+Vietnam+Pro:wght@400;500;700;800&display=swap" rel="stylesheet">
<style>
:root{--bg:#eef4f0;--card:#fff;--ink:#12261b;--mute:#5d7266;--line:#dbe6df;--g:#1f8a5b;--g2:#e3f3ea;--y:#f4b942;--r:#e4572e;--b:#3a7bd5;--sh:0 8px 28px rgba(18,38,27,.08)}
[data-t=dark]{--bg:#0e1a14;--card:#16261d;--ink:#e8f2ec;--mute:#8fa89a;--line:#25392e;--g2:#1c3a2b;--sh:none}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.55 "Be Vietnam Pro",system-ui,sans-serif}
.hero{background:linear-gradient(120deg,#16694a,#1f8a5b 55%,#5cb87a);color:#fff;padding:22px 20px 64px}
.wrap{max-width:980px;margin:0 auto}
.top{display:flex;justify-content:space-between;align-items:center;gap:12px}
.brand{font-weight:800;font-size:1.5rem;letter-spacing:-.02em}.sub{opacity:.85;margin:4px 0 0}
.ico{background:rgba(255,255,255,.18);border:0;color:#fff;border-radius:10px;padding:8px 12px;font:inherit;cursor:pointer}
nav{display:flex;gap:6px;flex-wrap:wrap;margin:-30px auto 20px;max-width:980px;padding:0 20px}
nav button{flex:1;min-width:110px;border:0;background:var(--card);color:var(--mute);font:inherit;font-weight:500;padding:13px 10px;border-radius:14px;cursor:pointer;box-shadow:var(--sh)}
nav button.on{background:var(--ink);color:var(--bg);font-weight:700}
main{padding:0 20px 70px}section{display:none}section.on{display:block}
.card{background:var(--card);border-radius:18px;padding:20px;margin-bottom:16px;box-shadow:var(--sh)}
h2{margin:0 0 12px;font-size:1.15rem}h3{margin:14px 0 6px;font-size:1rem}
.row{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:16px}
label{display:block;font-size:.85rem;color:var(--mute);margin-bottom:10px}
input,select{width:100%;margin-top:4px;padding:10px 12px;font:inherit;color:var(--ink);background:var(--bg);border:1px solid var(--line);border-radius:10px}
:focus-visible{outline:3px solid var(--y);outline-offset:2px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:0 12px}
.btn{background:var(--g);color:#fff;border:0;padding:10px 18px;border-radius:10px;font:inherit;font-weight:700;cursor:pointer;margin:2px 4px 2px 0}
.btn.y{background:var(--y);color:#2b2100}.btn.o{background:transparent;color:var(--ink);border:1px solid var(--line)}.btn.s{padding:5px 11px;font-size:.85rem}
table{width:100%;border-collapse:collapse;font-size:.93rem}th,td{text-align:left;padding:8px 5px;border-bottom:1px solid var(--line)}
th{color:var(--mute);font-weight:500}.n{text-align:right}.mute{color:var(--mute);font-size:.88rem}
.ring{--p:0;--c:var(--g);width:150px;aspect-ratio:1;border-radius:50%;background:conic-gradient(var(--c) calc(var(--p)*1%),var(--line) 0);display:grid;place-items:center;margin:auto}
.ring>div{width:76%;aspect-ratio:1;border-radius:50%;background:var(--card);display:grid;place-items:center;text-align:center;line-height:1.2}
.ring b{font-size:1.7rem;font-weight:800}
.mac{margin:10px 0}.mac .bar{height:8px;border-radius:6px;background:var(--line);overflow:hidden}.mac i{display:block;height:100%;transition:width .4s}
.chips{display:flex;gap:6px;flex-wrap:wrap;margin:10px 0}
.chip{border:1px solid var(--line);background:transparent;color:var(--ink);padding:5px 12px;border-radius:20px;font:inherit;font-size:.85rem;cursor:pointer}
.chip.on{background:var(--g);border-color:var(--g);color:#fff}
.cup{width:34px;height:42px;border:2px solid var(--b);border-radius:4px 4px 12px 12px;background:transparent;cursor:pointer;margin:2px}.cup.f{background:var(--b)}
.list{max-height:340px;overflow:auto}.err{color:var(--r);margin:6px 0}
.big{font-size:2.2rem;font-weight:800;color:var(--g);line-height:1.1}.stats{display:flex;flex-wrap:wrap;gap:24px;margin:8px 0}.stats span{display:block;font-size:.8rem;color:var(--mute)}
.tag{display:inline-block;background:var(--g2);color:var(--g);border-radius:8px;padding:2px 10px;font-size:.85rem;font-weight:700}
.toast{position:fixed;bottom:20px;left:50%;transform:translateX(-50%);background:var(--ink);color:var(--bg);padding:10px 18px;border-radius:12px;opacity:0;pointer-events:none;transition:opacity .25s}.toast.on{opacity:1}
@media print{.hero,nav,.noprint{display:none}body{background:#fff}.card{box-shadow:none;border:1px solid #ccc}}

.hero{padding-bottom:84px;position:relative;overflow:hidden}
.hero:before,.hero:after{content:"";position:absolute;border-radius:50%;background:rgba(255,255,255,.09)}
.hero:before{width:340px;height:340px;right:-80px;top:-120px}.hero:after{width:200px;height:200px;left:-60px;bottom:-90px}
.hero .wrap{position:relative;z-index:1}
.herobody{display:flex;align-items:center;gap:20px;justify-content:space-between;margin-top:14px}
h1{margin:0;font-size:clamp(1.9rem,5vw,3rem);font-weight:800;line-height:1.1;letter-spacing:-.02em}
.sub{max-width:460px;margin:10px 0 14px}.strip{font-size:1.9rem;letter-spacing:6px}
.heroimg{width:min(280px,38vw);flex:none;filter:drop-shadow(0 12px 18px rgba(0,0,0,.25))}
.card{border-radius:22px}
.fg{display:grid;grid-template-columns:repeat(auto-fill,minmax(165px,1fr));gap:14px}
.fc{background:var(--bg);border-radius:16px;overflow:hidden;transition:transform .2s,box-shadow .2s}
.fc:hover{transform:translateY(-3px);box-shadow:var(--sh)}
.tile{position:relative;overflow:hidden;display:grid;place-items:center;height:110px;font-size:3.4rem}
.tile img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.fb{padding:10px 12px 12px;display:flex;flex-direction:column;gap:3px}.fb b{line-height:1.25}
.fm{display:flex;justify-content:space-between;align-items:center;gap:6px;margin:4px 0 6px;flex-wrap:wrap}
.kc{background:var(--y);color:#2b2100;font-weight:700;font-size:.8rem;border-radius:8px;padding:2px 8px}
.t-sang{background:linear-gradient(135deg,#ffe2a6,#ffb36b)}.t-com{background:linear-gradient(135deg,#fff3c4,#f3d98a)}
.t-man{background:linear-gradient(135deg,#ffd0c2,#f59a82)}.t-rau{background:linear-gradient(135deg,#d3f5c9,#7fd08a)}
.t-canh{background:linear-gradient(135deg,#cfeeff,#8fc9ee)}.t-mot_mon{background:linear-gradient(135deg,#ffe0b8,#f4a259)}
.t-phu{background:linear-gradient(135deg,#ffd6e8,#f79fc4)}.t-mine{background:linear-gradient(135deg,#e2dcff,#b3a5f5)}
.drop{display:grid;place-items:center;gap:4px;border:2px dashed var(--g);background:var(--g2);border-radius:18px;padding:30px 16px;cursor:pointer;text-align:center;color:var(--ink);font-size:1rem;margin:10px 0}
.drop span{font-size:3rem}.drop:hover{background:var(--g);color:#fff}.drop:hover small{color:#fff}
@media(max-width:600px){.heroimg{display:none}.strip{font-size:1.5rem}}

.hero{background:linear-gradient(120deg,#0f5c43,#1f8a5b,#4cc38a,#f4b942);background-size:300% 300%;animation:gm 14s ease infinite}
@keyframes gm{50%{background-position:100% 50%}}
.fl{position:absolute;font-size:2rem;opacity:.3;animation:fl 7s ease-in-out infinite;pointer-events:none}
@keyframes fl{50%{transform:translateY(-18px) rotate(10deg)}}
nav{position:sticky;top:8px;z-index:9}nav button{min-width:96px;backdrop-filter:blur(8px)}
nav button.on{background:linear-gradient(135deg,var(--g),#16694a);color:#fff}
.pill{display:inline-block;background:rgba(255,255,255,.22);backdrop-filter:blur(6px);padding:5px 14px;border-radius:20px;margin:4px 6px 0 0;font-weight:700;font-size:.9rem}
.tip{background:linear-gradient(120deg,var(--g2),var(--card));border-left:5px solid var(--y);border-radius:16px;padding:12px 16px;margin-bottom:16px;box-shadow:var(--sh)}
.card{border:1px solid var(--line)}.ring{box-shadow:0 0 0 6px var(--g2),0 10px 30px rgba(31,138,91,.25)}
.bar2{height:12px;border-radius:8px;background:var(--line);overflow:hidden}.bar2 i{display:block;height:100%;background:linear-gradient(90deg,var(--g),var(--y));transition:width .5s}
.bars{display:flex;align-items:flex-end;gap:8px;height:130px;position:relative;border-bottom:1px solid var(--line)}
.bc{flex:1;height:100%;display:flex;align-items:flex-end}.bc i{width:100%;border-radius:8px 8px 0 0;min-height:3px;transition:height .5s}
.bl{display:flex;gap:8px;margin-top:4px}.bl small{flex:1;text-align:center;color:var(--mute);font-size:.72rem}
.gl{position:absolute;left:0;right:0;border-top:2px dashed var(--y);z-index:1}
.bg{display:grid;grid-template-columns:repeat(auto-fill,minmax(105px,1fr));gap:10px}
.bd{text-align:center;padding:12px 6px;border-radius:16px;background:var(--bg);filter:grayscale(1);opacity:.5}
.bd.on{filter:none;opacity:1;background:var(--g2)}.bd span{font-size:2.2rem;display:block}.bd small{font-size:.75rem}
.opts{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:8px 0}.opts .btn{margin:0;font-size:1.1rem}
.opts .ok{background:var(--g);color:#fff}.opts .bad{background:var(--r);color:#fff}
.spin{text-align:center;min-height:170px;padding-top:12px}.spinem{font-size:4.5rem}
@media(prefers-reduced-motion:reduce){.hero,.fl{animation:none}}
</style></head><body>
<div class="hero"><span class="fl" style="left:6%;top:38%">🥑</span><span class="fl" style="left:46%;top:12%;animation-delay:1.5s">🍋</span><span class="fl" style="left:60%;top:62%;animation-delay:3s">🥕</span><span class="fl" style="left:90%;top:20%;animation-delay:2s">🍓</span>
<div class="wrap"><div class="top"><div class="brand">Bếp Calo</div>
<button class="ico" id="theme" aria-label="Đổi giao diện sáng tối">Sáng / tối</button></div>
<div class="herobody"><div><h1>Ăn ngon, ăn đủ, sống khỏe.</h1>
<p class="sub">Tra calo món Việt, ghi nhật ký ăn uống và lên thực đơn theo mục tiêu của bạn.</p>
<div class="strip" aria-hidden="true">🍜 🍚 🥗 🍤 🍊 🥖 🍲</div><div id="heroChips"></div></div>
<svg class="heroimg" viewBox="0 0 240 175" aria-hidden="true"><g fill="none" stroke="#fff" stroke-width="5" stroke-linecap="round" opacity=".75"><path d="M90 44c-10-10 10-18 0-30M120 44c-10-10 10-18 0-30M150 44c-10-10 10-18 0-30"/></g>
<path d="M118 70l92-52M130 76l92-52" stroke="#a87038" stroke-width="5" stroke-linecap="round"/>
<path d="M24 82h192c0 54-40 86-96 86S24 136 24 82z" fill="#fff"/><path d="M32 106h176c-6 10-12 18-20 24H52c-8-6-14-14-20-24z" fill="#e4572e" opacity=".85"/>
<ellipse cx="120" cy="82" rx="96" ry="22" fill="#f0a64a"/><path d="M52 82q22-14 44 0t44 0t44 0" stroke="#fff3c9" stroke-width="5" fill="none" stroke-linecap="round"/>
<circle cx="78" cy="76" r="8" fill="#58b368"/><circle cx="164" cy="78" r="7" fill="#58b368"/><circle cx="120" cy="74" r="12" fill="#fff"/><circle cx="120" cy="74" r="5.5" fill="#f4b942"/></svg></div></div></div>
<nav><button class="on" data-t="today">🏠 Hôm nay</button><button data-t="foods">🔎 Tra món</button><button data-t="needs">🧮 Nhu cầu</button><button data-t="menu">📋 Thực đơn</button><button data-t="photo">📸 Chụp ảnh</button><button data-t="work">💪 Tập luyện</button><button data-t="prog">🏅 Tiến độ</button><button data-t="fun">🎲 Vui</button></nav>
<main><div class="wrap">

<section id="today" class="on"><div class="tip" id="tip"></div><div class="row">
<div class="card"><h2>Năng lượng hôm nay</h2><div class="ring" id="ring"><div><div><b id="eaten">0</b><br><span class="mute">/ <span id="goalTxt"></span> kcal</span></div></div></div>
<p class="mute" id="left" style="text-align:center"></p>
<label style="max-width:220px;margin:auto">Mục tiêu mỗi ngày (kcal)<input id="goal" type="number"></label></div>
<div class="card"><h2>Dinh dưỡng</h2><div id="macros"></div>
<h3>Nước uống <span class="mute" id="waterTxt"></span></h3><div id="cups"></div></div></div>
<div class="card"><h2>Nhật ký</h2><div id="log"></div><button class="btn o s" id="clear">Xóa nhật ký hôm nay</button></div></section>

<section id="foods"><div class="card"><h2>Tìm món ăn</h2>
<div class="grid"><label>Thêm vào<select id="mealSel"><option>Bữa sáng</option><option>Bữa trưa</option><option>Bữa tối</option><option>Bữa phụ</option></select></label>
<label>Tìm kiếm<input id="q" type="search" placeholder="phở, cơm, chuối..."></label></div>
<div class="chips" id="chips"></div><div id="ft" class="fg"></div></div>
<div class="card"><h2>Thêm món của riêng bạn</h2><div class="grid">
<label>Tên món<input id="cn"></label><label>Khẩu phần<input id="cs" value="1 phần"></label>
<label>kcal<input id="ck" type="number"></label><label>Đạm (g)<input id="cp" type="number" value="0"></label>
<label>Tinh bột (g)<input id="cc" type="number" value="0"></label><label>Béo (g)<input id="cf" type="number" value="0"></label></div>
<button class="btn" id="addC">Lưu món</button><span class="err" id="cErr"></span></div></section>

<section id="needs"><div class="card"><h2>Thông tin cơ thể</h2><div class="grid">
<label>Giới tính<select id="sex"><option value="nam">Nam</option><option value="nu">Nữ</option></select></label>
<label>Tuổi<input id="age" type="number" value="30"></label><label>Chiều cao (cm)<input id="height" type="number" value="165"></label>
<label>Cân nặng (kg)<input id="weight" type="number" value="60"></label>
<label>Vận động<select id="activity"><option value="it">Ít</option><option value="nhe">Nhẹ (1–3 buổi/tuần)</option><option value="vua">Vừa (3–5 buổi)</option><option value="nhieu">Nhiều (6–7 buổi)</option></select></label>
<label>Mục tiêu<select id="gl"><option value="giu">Giữ cân</option><option value="giam">Giảm cân</option><option value="tang">Tăng cân</option></select></label></div>
<button class="btn" id="calc">Tính nhu cầu</button><div class="err" id="nErr"></div></div><div id="nOut"></div></section>

<section id="menu"><div class="card noprint"><h2>Lên thực đơn</h2>
<div class="grid"><label>Calo mỗi ngày<input id="kcal" type="number"></label>
<label>Kiểu thực đơn<select id="span"><option value="1">1 ngày</option><option value="7">7 ngày</option></select></label></div>
<button class="btn" id="gen">Tạo thực đơn</button><button class="btn y" id="shop">Danh sách đi chợ</button>
<button class="btn o" id="dl">Tải .txt</button><button class="btn o" onclick="print()">In</button><div class="err" id="mErr"></div></div>
<div id="mOut"></div></section>
<section id="photo"><div class="card"><h2>Chụp ảnh món ăn</h2>
<p class="mute">Chụp hoặc chọn ảnh bữa ăn, Claude sẽ nhận diện món và ước tính calo. Kết quả chỉ mang tính tham khảo.</p>
<label>Thêm vào<select id="phMeal"><option>Bữa sáng</option><option>Bữa trưa</option><option>Bữa tối</option><option>Bữa phụ</option></select></label>
<label class="drop" for="pf"><span>📷</span><b>Chụp ảnh hoặc chọn ảnh món ăn</b><small class="mute">Ảnh rõ nét, đủ sáng sẽ cho kết quả tốt hơn</small></label><input id="pf" type="file" accept="image/*" capture="environment" hidden>
<img id="prev" alt="Ảnh món ăn" style="display:none;max-width:100%;max-height:300px;border-radius:14px;margin-top:12px">
<div class="err" id="pErr"></div><div id="pOut"></div></div>
<div class="card"><h2>Khóa API Claude</h2><p class="mute" id="keySt"></p>
<label>Dán khóa (bắt đầu bằng sk-ant-)<input id="keyIn" type="password" autocomplete="off"></label>
<button class="btn" id="keyBtn">Lưu khóa</button><span class="err" id="keyErr"></span>
<p class="mute">Lấy khóa tại console.anthropic.com, mục API Keys (tài khoản cần có số dư tín dụng). Khóa được lưu trong file .apikey cạnh app.py, chỉ nằm trên máy của bạn.</p></div></section>

<section id="work"><div class="card"><h2>Tập luyện để đốt calo</h2>
<div class="grid"><label>Calo cần đốt (kcal)<input id="wk" type="number"></label>
<label>Cân nặng (kg)<input id="ww" type="number"></label>
<label>Chia trong<select id="wd"><option value="1">1 ngày</option><option value="3">3 ngày</option><option value="5">5 ngày</option><option value="7">7 ngày</option></select></label></div>
<button class="btn" id="wgo">Gợi ý bài tập</button><button class="btn o" id="wfill">Lấy lượng calo đang vượt hôm nay</button>
<div class="err" id="wErr"></div></div><div id="wOut"></div></section>
<section id="prog"><div class="row"><div class="card"><h2>Cấp độ của bạn</h2><div id="lvl"></div></div>
<div class="card"><h2>Calo 7 ngày qua</h2><div id="bars"></div></div></div>
<div class="card"><h2>Huy hiệu</h2><div class="bg" id="badges"></div></div>
<div class="card"><h2>Cân nặng</h2><div class="grid" style="max-width:420px"><label>Cân nặng hôm nay (kg)<input id="wi" type="number" step="0.1"></label></div>
<button class="btn" id="wsave">Lưu cân nặng</button><div id="wchart"></div></div></section>

<section id="fun"><div class="row"><div class="card"><h2>🎲 Hôm nay ăn gì?</h2>
<p class="mute">Bí món? Quay để chọn một món phù hợp với lượng calo còn lại hôm nay.</p>
<label>Thêm vào<select id="spMeal"><option>Bữa sáng</option><option>Bữa trưa</option><option>Bữa tối</option><option>Bữa phụ</option></select></label>
<button class="btn y" onclick="spin()">Quay món</button><div id="spinOut" class="spin"></div></div>
<div class="card"><h2>🧠 Đoán calo</h2><p class="mute" id="qscore"></p><div id="qBox"></div><p class="mute">Các đáp án được làm tròn đến 10 kcal.</p></div></div></section>
</div></main><div class="toast" id="toast"></div>
<script>
const $=s=>document.querySelector(s),loc=d=>new Date(d-d.getTimezoneOffset()*6e4).toISOString().slice(0,10),today=()=>loc(new Date()),
dayKey=o=>{const d=new Date();d.setDate(d.getDate()-o);return loc(d)};
const CAT={sang:"Bữa sáng",com:"Cơm",man:"Món mặn",rau:"Rau",canh:"Canh",mot_mon:"Món một tô",phu:"Ăn vặt, trái cây",mine:"Của tôi"};
const MEALS=["Bữa sáng","Bữa trưa","Bữa tối","Bữa phụ"];
let S={},FOODS=[],cat="all",MENU=null;
try{S=JSON.parse(localStorage.getItem("calo"))||{}}catch(e){}
if(S.day!==today()){S.day=today();S.log=[];S.water=0;S.burned=0}
S.burned=S.burned||0;S.hist=S.hist||{};S.weights=S.weights||[];S.bd=S.bd||[];S.goal=S.goal||1800;S.custom=S.custom||[];S.log=S.log||[];S.water=S.water||0;S.dark=S.dark||false;
const save=()=>{try{localStorage.setItem("calo",JSON.stringify(S))}catch(e){}};
const toast=t=>{const e=$("#toast");e.textContent=t;e.classList.add("on");setTimeout(()=>e.classList.remove("on"),1600)};
const post=async(u,d)=>{const r=await fetch(u,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(d)});return[r.ok,await r.json()]};
const applyTheme=()=>document.documentElement.dataset.t=S.dark?"dark":"light";applyTheme();
$("#theme").onclick=()=>{S.dark=!S.dark;applyTheme();save()};
document.querySelectorAll("nav button").forEach(b=>b.onclick=()=>{document.querySelectorAll("nav button,section").forEach(e=>e.classList.remove("on"));b.classList.add("on");$("#"+b.dataset.t).classList.add("on")});

function renderToday(){
  const t={kcal:0,protein:0,carb:0,fat:0};S.log.forEach(e=>{for(const k in t)t[k]+=e[k]*e.n});
  S.hist[S.day]={kcal:Math.round(t.kcal),goal:S.goal,water:S.water,burned:S.burned};const p=Math.max(0,t.kcal-S.burned)/S.goal*100;$("#goal").value=S.goal;$("#goalTxt").textContent=S.goal;$("#eaten").textContent=Math.round(t.kcal);
  const r=$("#ring");r.style.setProperty("--p",Math.min(100,p));r.style.setProperty("--c",p>110?"var(--r)":p>90?"var(--y)":"var(--g)");
  const d=Math.round(S.goal-t.kcal+S.burned);$("#left").textContent=(d>=0?`Còn ${d} kcal`:`Vượt ${-d} kcal`)+(S.burned?` (đã đốt ${S.burned} kcal)`:"");
  const M=[["Đạm",t.protein,S.goal*.2/4,"var(--b)"],["Tinh bột",t.carb,S.goal*.5/4,"var(--y)"],["Chất béo",t.fat,S.goal*.3/9,"var(--r)"]];
  $("#macros").innerHTML=M.map(m=>`<div class="mac"><div style="display:flex;justify-content:space-between"><span>${m[0]}</span><span class="mute">${Math.round(m[1])} / ${Math.round(m[2])} g</span></div><div class="bar"><i style="width:${Math.min(100,m[1]/m[2]*100)}%;background:${m[3]}"></i></div></div>`).join("");
  $("#cups").innerHTML=[...Array(8)].map((_,i)=>`<button class="cup ${i<S.water?"f":""}" aria-label="Ly nước ${i+1}" onclick="setWater(${i+1})"></button>`).join("");
  $("#waterTxt").textContent=`${S.water}/8 ly`;
  $("#log").innerHTML=S.log.length?MEALS.map(m=>{const L=S.log.filter(e=>e.meal===m);if(!L.length)return"";
    return`<h3>${m} <span class="tag">${Math.round(L.reduce((a,e)=>a+e.kcal*e.n,0))} kcal</span></h3><table>`+L.map(e=>{const i=S.log.indexOf(e);
    return`<tr><td>${em(e.name)} ${e.name}<br><span class="mute">${e.serving}</span></td><td class="n"><button class="btn o s" onclick="chg(${i},-1)">−</button> ${e.n} <button class="btn o s" onclick="chg(${i},1)">+</button></td><td class="n">${Math.round(e.kcal*e.n)}</td></tr>`}).join("")+"</table>"}).join(""):'<p class="mute">Chưa có món nào. Vào tab “Tra món” để thêm.</p>';
  renderProgress();save()}
const setWater=n=>{S.water=S.water===n?n-1:n;renderToday()};
const chg=(i,d)=>{S.log[i].n+=d;if(S.log[i].n<=0)S.log.splice(i,1);renderToday()};
$("#goal").onchange=e=>{S.goal=Math.max(800,+e.target.value||1800);$("#kcal").value=S.goal;renderToday()};
$("#clear").onclick=()=>{S.log=[];S.water=0;renderToday()};

const all=()=>FOODS.concat(S.custom);
function renderChips(){$("#chips").innerHTML=["all",...Object.keys(CAT)].map(c=>`<button class="chip ${cat===c?"on":""}" onclick="cat='${c}';renderChips();renderFoods()">${c==="all"?"Tất cả":CAT[c]}</button>`).join("")}
function addFood(i){const f=all()[i],m=$("#mealSel").value,e=S.log.find(x=>x.name===f.name&&x.meal===m);
  e?e.n++:S.log.push({name:f.name,serving:f.serving,kcal:f.kcal,protein:f.protein,carb:f.carb,fat:f.fat,meal:m,n:1});
  renderToday();toast(`Đã thêm ${f.name} vào ${m}`)}
$("#q").oninput=renderFoods;
$("#addC").onclick=()=>{const g=id=>$("#"+id).value,k=+g("ck");
  if(!g("cn").trim()||!(k>0)){$("#cErr").textContent="Nhập tên món và số kcal lớn hơn 0.";return}
  $("#cErr").textContent="";S.custom.push({name:g("cn").trim(),serving:g("cs")||"1 phần",kcal:k,protein:+g("cp")||0,carb:+g("cc")||0,fat:+g("cf")||0,cat:"mine"});
  $("#cn").value="";$("#ck").value="";save();renderFoods();toast("Đã lưu món của bạn")};

$("#calc").onclick=async()=>{const g=id=>$("#"+id).value;
  const[ok,d]=await post("/api/needs",{sex:g("sex"),age:g("age"),height:g("height"),weight:g("weight"),activity:g("activity"),goal:g("gl")});
  $("#nErr").textContent=ok?"":d.error;if(!ok){$("#nOut").innerHTML="";return}
  $("#nOut").innerHTML=`<div class="row"><div class="card"><div class="stats"><div><span>BMI</span><b class="big">${d.bmi}</b></div><div><span>Đánh giá</span><b>${d.status}</b></div></div>
  <p class="mute">Cân nặng hợp lý với chiều cao của bạn: ${d.ideal[0]}–${d.ideal[1]} kg.</p>
  <div class="stats"><div><span>BMR</span><b>${d.bmr} kcal</b></div><div><span>TDEE</span><b>${d.tdee} kcal</b></div><div><span>Nước nên uống</span><b>${d.water} lít</b></div></div></div>
  <div class="card"><span class="mute">Nên ăn mỗi ngày</span><div class="big">${d.target} kcal</div>
  <p class="mute">Gợi ý: đạm ${d.protein}g · tinh bột ${d.carb}g · béo ${d.fat}g</p>
  <button class="btn" onclick="useGoal(${d.target})">Đặt làm mục tiêu hằng ngày</button></div></div>`};
function useGoal(k){S.goal=k;$("#kcal").value=k;renderToday();toast("Đã đặt mục tiêu "+k+" kcal")}

async function genMenu(){const[ok,d]=await post($("#span").value==="7"?"/api/week":"/api/menu",{kcal:$("#kcal").value});
  $("#mErr").textContent=ok?"":d.error;if(!ok)return;MENU=d;
  $("#mOut").innerHTML=d.days.map((day,i)=>`<div class="card"><h2>${d.days.length>1?"Ngày "+(i+1):"Thực đơn hôm nay"} <span class="tag">${day.total} kcal</span></h2>`+
  day.meals.map(m=>`<h3>${m.meal} · ${m.kcal} kcal</h3><table>`+m.items.map(r=>`<tr><td>${em(r.name)} ${r.name}<br><span class="mute">${r.qty} × ${r.unit}</span></td><td class="n mute">${r.protein}/${r.carb}/${r.fat} g</td><td class="n">${r.kcal}</td></tr>`).join("")+"</table>").join("")+"</div>").join("")}
$("#gen").onclick=genMenu;
const shopList=()=>{const m={};MENU.days.forEach(d=>d.meals.forEach(x=>x.items.forEach(r=>{const k=r.name+"|"+r.unit;m[k]=(m[k]||0)+r.qty})));
  return Object.entries(m).map(([k,v])=>{const[n,u]=k.split("|");return`${n}: ${+v.toFixed(2)} × ${u}`})};
$("#shop").onclick=()=>{if(!MENU){$("#mErr").textContent="Hãy tạo thực đơn trước.";return}
  $("#mOut").insertAdjacentHTML("afterbegin",`<div class="card"><h2>Danh sách đi chợ</h2><ul>${shopList().map(x=>`<li>${x}</li>`).join("")}</ul></div>`)};
$("#dl").onclick=()=>{if(!MENU){$("#mErr").textContent="Hãy tạo thực đơn trước.";return}
  const t=MENU.days.map((d,i)=>`NGÀY ${i+1} (${d.total} kcal)\n`+d.meals.map(m=>`- ${m.meal} (${m.kcal} kcal)\n`+m.items.map(r=>`    ${r.name}: ${r.qty} × ${r.unit}`).join("\n")).join("\n")).join("\n\n")+"\n\nDANH SÁCH ĐI CHỢ\n"+shopList().join("\n");
  const a=document.createElement("a");a.href=URL.createObjectURL(new Blob([t],{type:"text/plain;charset=utf-8"}));a.download="thuc-don.txt";a.click()};

const EM=[["bánh mì","🥖"],["canh","🍲"],["phở","🍜"],["bún","🍜"],["hủ tiếu","🍜"],["mì","🍜"],["cơm","🍚"],["xôi","🍙"],["cháo","🥣"],["gỏi","🥗"],["trứng","🍳"],["gà","🍗"],["cá","🐟"],["tôm","🍤"],["bò","🥩"],["thịt","🥩"],["sườn","🍖"],["đậu","🥡"],["salad","🥗"],["su su","🥒"],["rau","🥬"],["chuối","🍌"],["táo","🍎"],["cam","🍊"],["đu đủ","🍈"],["yến mạch","🥣"],["sữa","🥛"],["hạnh nhân","🌰"],["khoai","🍠"],["bánh","🥟"]];
const em=n=>{n=n.toLowerCase();return(EM.find(e=>n.includes(e[0]))||[0,"🍽️"])[1]};
const esc=s=>String(s).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));

let PH=[];
$("#pf").onchange=async e=>{const f=e.target.files[0];if(!f)return;
  $("#pErr").textContent="";$("#pOut").innerHTML='<p class="mute">Đang phân tích ảnh...</p>';
  try{const img=await createImageBitmap(f),k=Math.min(1,1024/Math.max(img.width,img.height)),c=document.createElement("canvas");
    c.width=img.width*k;c.height=img.height*k;c.getContext("2d").drawImage(img,0,0,c.width,c.height);
    const url=c.toDataURL("image/jpeg",.8);$("#prev").src=url;$("#prev").style.display="block";
    const[ok,d]=await post("/api/photo",{image:url.split(",")[1]});
    if(!ok){$("#pOut").innerHTML="";$("#pErr").textContent=d.error;return}
    PH=d.items;renderPhoto(d.note)}
  catch(x){$("#pOut").innerHTML="";$("#pErr").textContent="Không đọc được ảnh này. Hãy thử ảnh khác."}};
function renderPhoto(note){$("#pOut").innerHTML=PH.length?`<table><tr><th>Món</th><th class=n>kcal</th><th class=n>Đ/B/C</th><th></th></tr>`+
  PH.map((f,i)=>`<tr><td>${em(f.name)} ${esc(f.name)}<br><span class="mute">${esc(f.serving)}</span></td><td class="n">${f.kcal}</td><td class="n mute">${f.protein}/${f.carb}/${f.fat}</td><td class="n"><button class="btn s" onclick="addPh(${i})">Thêm</button></td></tr>`).join("")+
  `</table><p>Tổng ước tính: <b>${PH.reduce((a,f)=>a+f.kcal,0)} kcal</b></p><button class="btn" onclick="PH.forEach((_,i)=>addPh(i))">Thêm tất cả</button><p class="mute">${esc(note||"")}</p>`
  :'<p class="mute">Không nhận diện được món ăn trong ảnh. Hãy chụp rõ hơn và đủ sáng.</p>'}
function addPh(i){const f=PH[i],m=$("#phMeal").value;S.log.push({name:f.name,serving:f.serving,kcal:f.kcal,protein:f.protein,carb:f.carb,fat:f.fat,meal:m,n:1});S.nPhoto=(S.nPhoto||0)+1;renderToday();toast(`Đã thêm ${f.name} vào ${m}`)}

$("#ww").value=S.w||60;$("#wk").value=300;
$("#wfill").onclick=()=>{const e=Math.round(S.log.reduce((a,x)=>a+x.kcal*x.n,0)-S.goal-S.burned);
  if(e>0)$("#wk").value=e;else toast("Hôm nay bạn chưa vượt mục tiêu calo")};
$("#wgo").onclick=async()=>{S.w=+$("#ww").value;save();
  const[ok,d]=await post("/api/workout",{kcal:$("#wk").value,weight:$("#ww").value,days:$("#wd").value});
  $("#wErr").textContent=ok?"":d.error;if(!ok){$("#wOut").innerHTML="";return}
  $("#wOut").innerHTML=`<div class="card"><p>Đốt <b>${d.kcal} kcal</b> tương đương khoảng ${d.fat_g} g mỡ. ${d.warn}</p>
  <div class="fg">`+
  d.items.map(x=>`<div class="fc"><div class="tile t-sang" style="height:80px">${x.icon}</div><div class="fb"><b>${x.name}</b><span class="kc" style="align-self:flex-start">${x.minutes} phút</span><span class="mute">${x.per_day} phút mỗi ngày</span></div></div>`).join("")+
  `</div><p class="mute">Ước tính theo chỉ số MET, thực tế phụ thuộc cường độ. Hãy khởi động kỹ và nghỉ ngay nếu thấy đau hoặc chóng mặt.</p>
  <button class="btn" onclick="burn(${d.per_day_kcal})">Ghi nhận buổi tập hôm nay (${d.per_day_kcal} kcal)</button></div>`};
const burn=k=>{S.burned+=k;renderToday();toast(`Đã ghi nhận đốt ${k} kcal`)};

const tile=f=>`<div class="tile t-${f.cat||"mine"}"><span>${em(f.name)}</span>${f.slug?`<img src="/static/foods/${f.slug}.jpg" alt="" loading="lazy" onerror="this.remove()">`:""}</div>`;
function renderFoods(){const q=$("#q").value.trim().toLowerCase(),A=all();
  const R=A.filter(f=>(cat==="all"||f.cat===cat)&&f.name.toLowerCase().includes(q));
  $("#ft").innerHTML=R.length?R.map(f=>`<div class="fc">${tile(f)}<div class="fb"><b>${esc(f.name)}</b><span class="mute">${esc(f.serving)}</span>
  <div class="fm"><span class="kc">${f.kcal} kcal</span><span class="mute">Đ${f.protein} · B${f.carb} · C${f.fat}</span></div>
  <button class="btn s" onclick="addFood(${A.indexOf(f)})">Thêm</button></div></div>`).join(""):'<p class="mute">Không tìm thấy món phù hợp.</p>'}
const keyStatus=async()=>{const d=await(await fetch("/api/key")).json();$("#keySt").textContent=d.has?"Đã có khóa API. Bạn có thể dùng tính năng chụp ảnh.":"Chưa có khóa API. Hãy dán khóa vào ô bên dưới."};
$("#keyBtn").onclick=async()=>{const[ok,d]=await post("/api/key",{key:$("#keyIn").value});$("#keyErr").textContent=ok?"":d.error;if(ok){$("#keyIn").value="";keyStatus();toast("Đã lưu khóa API")}};
keyStatus();

const TIPS=["Uống một ly nước trước bữa ăn giúp bạn no sớm hơn.","Ăn chậm, nhai kỹ: não cần khoảng 20 phút để nhận tín hiệu no.","Một nửa đĩa cơm nên là rau xanh.","Ngủ đủ 7–8 tiếng giúp kiểm soát cảm giác thèm ăn.","Đi bộ 10 phút sau bữa ăn giúp ổn định đường huyết.","Ưu tiên đạm ở bữa sáng để no lâu hơn.","Trái cây nguyên quả tốt hơn nước ép vì còn nhiều chất xơ.","Chuẩn bị sẵn đồ ăn nhẹ lành mạnh để tránh ăn vặt tùy hứng."];
$("#tip").textContent="💡 "+TIPS[new Date().getDate()%TIPS.length];
const H=()=>Object.values(S.hist),eaten=()=>S.log.reduce((a,x)=>a+x.kcal*x.n,0);
function streak(){let n=0,o=(S.hist[S.day]||{}).kcal>0?0:1;for(;;o++){const h=S.hist[dayKey(o)];if(h&&h.kcal>0)n++;else break}return n}
const pts=()=>H().reduce((a,h)=>a+(h.kcal>0?10:0)+(h.water>=8?5:0)+(h.burned>0?10:0)+(h.kcal>0&&h.kcal>=h.goal*.9&&h.kcal<=h.goal*1.1?15:0),0)+(S.nPhoto||0)*3+(S.qb||0)*2;
const BADGES=[["🔥","Chuỗi 3 ngày",()=>streak()>=3],["🏆","Chuỗi 7 ngày",()=>streak()>=7],["💧","Uống đủ 8 ly",()=>H().some(h=>h.water>=8)],
["🎯","Đúng mục tiêu",()=>H().some(h=>h.kcal>0&&h.kcal>=h.goal*.9&&h.kcal<=h.goal*1.1)],["💪","Đốt 300 kcal",()=>H().some(h=>h.burned>=300)],
["📸","Chụp ảnh đầu tiên",()=>(S.nPhoto||0)>0],["🧠","Đoán đúng 5 liên tiếp",()=>(S.qb||0)>=5],["⚖️","Theo dõi cân nặng",()=>S.weights.length>=2]];
function renderProgress(){const st=streak(),P=pts(),lv=Math.floor(P/100)+1;
  $("#heroChips").innerHTML=`<span class="pill">🔥 Chuỗi ${st} ngày</span><span class="pill">⭐ Cấp ${lv}</span>`;
  $("#lvl").innerHTML=`<div class="stats"><div><span>Cấp</span><b class="big">${lv}</b></div><div><span>Điểm</span><b class="big">${P}</b></div><div><span>Chuỗi ngày</span><b class="big">${st}</b></div></div><div class="bar2"><i style="width:${P%100}%"></i></div><p class="mute">Còn ${100-P%100} điểm để lên cấp ${lv+1}. Điểm đến từ ghi nhật ký, uống đủ nước, tập luyện và ăn đúng mục tiêu.</p>`;
  const D=[6,5,4,3,2,1,0].map(o=>[dayKey(o),S.hist[dayKey(o)]]),mx=Math.max(S.goal*1.2,...D.map(d=>d[1]?d[1].kcal:0));
  $("#bars").innerHTML=`<div class="bars"><div class="gl" style="bottom:${S.goal/mx*100}%"></div>`+D.map(([k,h])=>{const v=h?h.kcal:0;return`<div class="bc"><i title="${v} kcal" style="height:${v/mx*100}%;background:${v>S.goal*1.1?"var(--r)":v>0?"var(--g)":"var(--line)"}"></i></div>`}).join("")+
    `</div><div class="bl">`+D.map(([k])=>`<small>${k.slice(8)}/${k.slice(5,7)}</small>`).join("")+`</div><p class="mute">Đường nét đứt là mục tiêu ${S.goal} kcal.</p>`;
  const bs=BADGES.map(b=>[b,b[2]()]);
  $("#badges").innerHTML=bs.map(([b,ok])=>`<div class="bd ${ok?"on":""}"><span>${b[0]}</span><small>${b[1]}</small></div>`).join("");
  const nb=bs.filter(([b,ok])=>ok&&!S.bd.includes(b[1]));
  if(nb.length){if(S.bdInit)toast(`🏅 Huy hiệu mới: ${nb[0][0][1]}`);S.bd.push(...nb.map(([b])=>b[1]))}S.bdInit=1;
  const W=S.weights.slice(-12);
  if(W.length<2)$("#wchart").innerHTML='<p class="mute">Lưu ít nhất 2 lần cân nặng để xem biểu đồ.</p>';
  else{const lo=Math.min(...W.map(x=>x.w))-1,hi=Math.max(...W.map(x=>x.w))+1,P2=W.map((x,i)=>[20+i*360/(W.length-1),110-(x.w-lo)/(hi-lo)*100]),df=W[W.length-1].w-W[0].w;
    $("#wchart").innerHTML=`<svg viewBox="0 0 400 130" style="width:100%;max-width:520px"><polyline points="${P2.map(q=>q.join(",")).join(" ")}" fill="none" stroke="var(--g)" stroke-width="3" stroke-linejoin="round"/>`+
    P2.map((q,i)=>`<circle cx="${q[0]}" cy="${q[1]}" r="4.5" fill="var(--y)"><title>${W[i].d}: ${W[i].w} kg</title></circle>`).join("")+
    `</svg><p class="mute">Từ ${W[0].w} kg đến ${W[W.length-1].w} kg (${df>0?"+":""}${df.toFixed(1)} kg).</p>`}}
$("#wsave").onclick=()=>{const w=+$("#wi").value;if(!(w>=20&&w<=300)){toast("Nhập cân nặng từ 20 đến 300 kg");return}
  const e={d:S.day,w},i=S.weights.findIndex(x=>x.d===S.day);i>=0?S.weights[i]=e:S.weights.push(e);S.w=w;$("#ww").value=w;renderProgress();save();toast("Đã lưu cân nặng")};
$("#wi").value=S.w||"";

let Q=null;
function newQ(){const A=all(),f=A[Math.floor(Math.random()*A.length)],r=Math.round(f.kcal/10)*10,o=new Set([r]);
  while(o.size<4)o.add(Math.max(10,Math.round(r*(.4+Math.random()*1.4)/10)*10));
  Q={f,r,o:[...o].sort(()=>Math.random()-.5),done:false};renderQ()}
function renderQ(){const{f,o}=Q;$("#qscore").textContent=`Chuỗi đúng: ${S.qs||0} · Kỷ lục: ${S.qb||0}`;
  $("#qBox").innerHTML=`<div class="fc" style="max-width:240px;margin:auto">${tile(f)}<div class="fb"><b>${esc(f.name)}</b><span class="mute">${esc(f.serving)}</span></div></div><p style="text-align:center">Món này khoảng bao nhiêu kcal?</p><div class="opts">`+
  o.map(v=>`<button class="btn o" onclick="ans(${v},this)">${v}</button>`).join("")+`</div><div id="qres"></div>`}
function ans(v,b){if(Q.done)return;Q.done=true;const ok=v===Q.r;S.qs=ok?(S.qs||0)+1:0;S.qb=Math.max(S.qb||0,S.qs);
  document.querySelectorAll("#qBox .opts button").forEach(x=>{if(+x.textContent===Q.r)x.classList.add("ok");else if(x===b)x.classList.add("bad")});
  $("#qres").innerHTML=`<p style="text-align:center">${ok?"🎉 Chính xác!":"😅 Chưa đúng."} Thực tế là ${Q.f.kcal} kcal.</p><div style="text-align:center"><button class="btn" onclick="newQ()">Câu tiếp theo</button></div>`;
  $("#qscore").textContent=`Chuỗi đúng: ${S.qs} · Kỷ lục: ${S.qb}`;renderProgress();save()}

function spin(){clearInterval(window.sp);const A=all(),left=S.goal-eaten()+S.burned,pool=A.filter(f=>f.kcal<=Math.max(left,150)),el=$("#spinOut");let n=0;
  window.sp=setInterval(()=>{const f=pool[Math.floor(Math.random()*pool.length)];
    if(++n<15){el.innerHTML=`<div class="spinem">${em(f.name)}</div><b>${esc(f.name)}</b>`;return}
    clearInterval(window.sp);
    el.innerHTML=`<div class="fc" style="max-width:240px;margin:auto;text-align:left">${tile(f)}<div class="fb"><b>${esc(f.name)}</b><span class="mute">${esc(f.serving)}</span><div class="fm"><span class="kc">${f.kcal} kcal</span></div><button class="btn s" onclick="$('#mealSel').value=$('#spMeal').value;addFood(${A.indexOf(f)})">Thêm vào nhật ký</button></div></div><p class="mute">Hôm nay còn khoảng ${Math.max(0,Math.round(left))} kcal.</p>`},90)}

$("#kcal").value=S.goal;renderChips();renderToday();
fetch("/api/foods").then(r=>r.json()).then(d=>{FOODS=d;renderFoods();newQ()});
</script></body></html>"""


@app.get("/")
def index():
    return PAGE


if __name__ == "__main__":
    app.run(debug=True)
