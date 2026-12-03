"""Build docs/data/*.json from _original/catalog.json + Google Sheets schedule_new.csv + teachers.csv.
Run: python3 tools/make_data.py
"""
import csv
import datetime
import difflib
import hashlib
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from i18n_data import DESC_TR, TEACH

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ORIG = os.path.join(ROOT, "_original")
OUT = os.path.join(ROOT, "docs", "data")
os.makedirs(OUT, exist_ok=True)

FORM_URL = "https://forms.gle/w3KRJmSDwuwjDRKx6"
WHATSAPP = "https://wa.me/77770357345"
INSTAGRAM = "https://www.instagram.com/doctrine_centre"

BIDI_RE = re.compile(r"[\u200e\u200f\ufeff]")
DATE_RE = re.compile(r"(\d{1,2})[.\-/](\d{1,2})[.\-/](\d{2,4})")
ISO_DATE_RE = re.compile(r"\b(20\d{2})-(\d{2})-(\d{2})\b")

NA_VALUES = {
    "", "не указано", "н/д", "n/a", "n/e", "n\\e", "na", "ne",
    "-", "—", "–", "tbd", "none", "null"
}


def strip_bidi(v):
    return BIDI_RE.sub("", str(v or ""))


def clean(v):
    s = strip_bidi(v).replace("—", "-").replace("–", "-")
    return re.sub(r"\s+", " ", s).strip()


def clean_ml(v):
    raw = strip_bidi(v).replace("—", "-").replace("–", "-")
    lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in raw.split("\n")]
    return "\n".join(ln for ln in lines if ln)


def is_na(v):
    return clean(v).lower() in NA_VALUES


def na(v):
    c = clean(v)
    return "" if c.lower() in NA_VALUES else c


def na_ml(v):
    c = clean_ml(v)
    return "" if c.lower() in NA_VALUES else c


def norm_title(v):
    s = clean(v).lower().replace("ё", "е")
    s = re.sub(r'[«»"“”\'`]', "", s)
    return re.sub(r"\s+", " ", s).strip()


def norm_price(v):
    t = na(v)
    if not t:
        return ""
    t = re.sub(r"(\d)\s*KZT", r"\1 KZT", t, flags=re.I)
    m = re.match(r"^(\d{1,3})\.(\d{3})$", t)
    if m:
        return f"{m.group(1)} {m.group(2)} KZT"
    if re.match(r"^[\d\s]+$", t):
        return re.sub(r"\s+", " ", t).strip() + " KZT"
    return t


def parse_dates(v):
    """Extract sorted [(y, m, d)] from dd.mm.yyyy or yyyy-mm-dd strings."""
    out = []
    s = str(v or "")
    for y, m, d in ISO_DATE_RE.findall(s):
        try:
            dt = datetime.date(int(y), int(m), int(d))
            out.append((dt.year, dt.month, dt.day))
        except ValueError:
            pass
    for d, m, y in DATE_RE.findall(s):
        yi = int(y)
        if yi < 100:
            yi += 2000
        try:
            dt = datetime.date(yi, int(m), int(d))
            out.append((dt.year, dt.month, dt.day))
        except ValueError:
            pass
    return sorted(set(out))


def date_tuple_to_iso(dt):
    return f"{dt[0]:04d}-{dt[1]:02d}-{dt[2]:02d}"


_RU = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "e",
    "ж": "zh", "з": "z", "и": "i", "й": "i", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "h", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    "ә": "a", "ғ": "g", "қ": "q", "ң": "n", "ө": "o", "ұ": "u", "ү": "u",
    "һ": "h", "і": "i",
}


def slugify(s):
    s = clean(s).lower()
    s = "".join(_RU.get(ch, ch) for ch in s)
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s[:60] or "course"


TEACHER_NORM = {
    "инна евгеньевна": "Лещинская-Попова Инна Евгеньевна\nОснователь центра Doctrine, врач-кардиолог с 20-летним стажем",
    "дилафруз муратжановна": "Халикназарова Дилафруз Муратжановна\nВрач-кардиолог высшей категории, врач ультразвуковой диагностики",
    "мария васильевна": "Фурман Мария Васильевна\nВрач-кардиолог, кандидат медицинских наук, специалист по кардиоонкологии",
    "алмаз темирбаевич": "Темирбаев Алмаз Темирбаевич\nПрактикующий кардиолог, автор методики обучения ЭКГ",
    "гузель рахматовна": "Алиева Гузель Рахматовна\nВрач-кардиолог высшей категории, специалист по функциональной диагностике и ЭКС",
    "саида юсуфовна": "Азим Саида Юсуфовна\nВрач-кардиолог, врач функциональной диагностики, преподаватель центра Doctrine",
    "саида юсуфовна, инна евгеньевна, карлыгаш болатовна": "Азим Саида Юсуфовна, Лещинская-Попова Инна Евгеньевна, Хахазова Карлыгаш Болатовна\nВрачи-кардиологи, специалисты по Холтеру и СМАД",
    "азимбаев галимжан сайдуллаевич": "Азимбаев Галимжан Сайдуллаевич\nСосудистый хирург, основатель клиники ARTVEN",
}


def norm_teacher(t):
    clean_t = na_ml(t)
    if not clean_t:
        return ""
    low = clean(clean_t).lower().strip().rstrip(",;")
    return TEACHER_NORM.get(low, clean_t)


def en_terms(s):
    """Replace Cyrillic cardiology terms left in EN texts (with declensions)."""
    s = re.sub(r"ХМ-?ЭКГ", "Holter ECG", s)
    s = re.sub(r"[Хх]олтер[а-яё]*", "Holter", s)
    s = re.sub(r"СМАД[А-Я]*|Смад[а-я]*|смад[а-я]*", "ABPM", s)
    s = s.replace("ЭКГ", "ECG").replace("экг", "ECG")
    return s


_TR_TABLE = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo",
    "ж": "zh", "з": "z", "и": "i", "й": "y", "к": "k", "л": "l", "м": "m",
    "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t", "у": "u",
    "ф": "f", "х": "kh", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "shch",
    "ъ": "", "ы": "y", "ь": "", "э": "e", "ю": "yu", "я": "ya",
    "ә": "a", "ғ": "gh", "қ": "q", "ң": "ng", "ө": "o", "ұ": "u", "ү": "u",
    "һ": "h", "і": "i",
}


def translit_en(s):
    out = []
    for ch in str(s or ""):
        low = ch.lower()
        if low in _TR_TABLE:
            lat = _TR_TABLE[low]
            out.append(lat[:1].upper() + lat[1:] if ch.isupper() else lat)
        else:
            out.append(ch)
    return "".join(out)


def tr_name(nm):
    nm = nm or ""
    return {"ru": nm, "kk": nm, "en": translit_en(nm)}


def tr_desc(d):
    d = na_ml(d)
    if not d:
        return {"ru": "", "kk": "", "en": ""}
    hit = DESC_TR.get(d.strip())
    if hit:
        return {"ru": d, "kk": hit["kk"], "en": en_terms(hit["en"])}
    return {"ru": d, "kk": d, "en": d}


def tr_teacher_field(tid, field, base):
    hit = TEACH.get(f"T{tid}", {}).get(field)
    if hit:
        return {"ru": base, "kk": hit["kk"], "en": en_terms(hit["en"])}
    return {"ru": base, "kk": base, "en": base}


# ---- Month / date / time parsing for Google Sheets schedule_new.csv ----

MONTHS_FULL = {
    "январь": 1, "января": 1, "февраль": 2, "февраля": 2,
    "март": 3, "марта": 3, "апрель": 4, "апреля": 4, "май": 5,
    "мая": 5, "июнь": 6, "июня": 6, "июль": 7, "июля": 7,
    "август": 8, "августа": 8, "сентябрь": 9, "сентября": 9,
    "октябрь": 10, "октября": 10, "ноябрь": 11, "ноября": 11,
    "декабрь": 12, "декабря": 12,
}
MONTHS_ABBR = {
    "янв": 1, "фев": 2, "мар": 3, "апр": 4, "май": 5, "мая": 5,
    "июн": 6, "июл": 7, "авг": 8, "сен": 9, "сент": 9,
    "окт": 10, "ноя": 11, "нояб": 11, "дек": 12,
}


def month_num(text):
    t = norm_title(text).replace(".", "")
    if not t:
        return None
    for k, v in MONTHS_FULL.items():
        if k in t:
            return v
    for k, v in MONTHS_ABBR.items():
        if re.search(rf"\b{k}", t):
            return v
    return None


def month_range_nums(text):
    """Extract ordered month numbers mentioned in a month cell, e.g. 'Октябрь - Ноябрь' -> [10, 11]."""
    t = norm_title(text).replace(".", "")
    if not t:
        return []
    hits = []
    for part in re.split(r"[-/,]+", t):
        m = month_num(part)
        if m and (not hits or hits[-1] != m):
            hits.append(m)
    if not hits:
        m = month_num(t)
        if m:
            hits.append(m)
    return hits


def explicit_year_in(text):
    m = re.search(r"\b(20\d{2})\b", str(text or ""))
    return int(m.group(1)) if m else None


def parse_day_list(v):
    """Parse cells like:
    - '09, 11, 12'
    - '29 (сен)\\n01 (окт)'
    - '26, 29 (окт)\\n2, 5, 9, 12, 16, 19 (нояб)'
    - '14.12.2026, 17.12.2026' or '2026-12-14'
    Returns list of (day, month_override_or_None, year_override_or_None).
    """
    out = []
    raw = strip_bidi(v).replace("—", "-").replace("–", "-")
    for ln in raw.split("\n"):
        ln = ln.strip()
        if not ln or is_na(ln):
            continue
        # Full ISO or dd.mm.yyyy dates on the line
        full_dates = parse_dates(ln)
        if full_dates:
            for y, m, d in full_dates:
                out.append((d, m, y))
            continue
        line_mon_match = re.search(r"\(([^)]+)\)", ln)
        line_mon = month_num(line_mon_match.group(1)) if line_mon_match else None
        line_yr = explicit_year_in(ln)
        for part in ln.split(","):
            part = part.strip()
            if not part:
                continue
            m = re.match(r"(\d{1,2})\s*(?:\(([^)]+)\))?", part)
            if not m:
                continue
            day = int(m.group(1))
            part_mon = month_num(m.group(2)) if m.group(2) else None
            mon = part_mon or line_mon
            yr = explicit_year_in(part) or line_yr
            out.append((day, mon, yr))
    return out


def parse_time_map(v):
    """'19:00 (09, 11)\\n11:00 (12)' -> ({9: '19:00', 11: '19:00', 12: '11:00'}, '')."""
    mapping, default = {}, ""
    raw = strip_bidi(v)
    for ln in raw.split("\n"):
        ln = ln.strip()
        if not ln or is_na(ln):
            continue
        m = re.match(r"(\d{1,2})[:.](\d{2})\s*(?:\(([^)]+)\))?", ln)
        if not m:
            continue
        tm = f"{int(m.group(1)):02d}:{m.group(2)}"
        if m.group(3):
            for d in re.findall(r"\d{1,2}", m.group(3)):
                mapping[int(d)] = tm
        else:
            default = tm
    return mapping, default


def parse_format(v, default="online"):
    t = norm_title(v)
    if not t or t in NA_VALUES:
        return default
    if any(w in t for w in ["офлайн", "оффлайн", "очно", "аудитор", "offline"]):
        return "offline"
    return "online"


def load_catalog():
    path = os.path.join(ORIG, "catalog.json")
    with open(path, encoding="utf-8") as f:
        items = json.load(f)
    return items


def build_matcher(catalog):
    """Match a sheet row to a catalog course by:
    1) explicit course_id column
    2) exact normalized title match (ru/kk/en)
    3) longest keyword substring match (prevents short words stealing specific courses)
    4) high-confidence fuzzy match (catches 1-2 char typos like 'Нагрузчное')
    """
    by_id = {c["id"]: c for c in catalog}
    title_index = {}
    kw_pairs = []
    fuzzy_pool = []

    for c in catalog:
        cid = c["id"]
        for t in (c.get("title") or {}).values():
            nt = norm_title(t)
            if nt:
                title_index[nt] = cid
                fuzzy_pool.append((nt, cid))
        for kw in c.get("keywords") or []:
            nkw = norm_title(kw)
            if nkw:
                kw_pairs.append((nkw, cid))
                fuzzy_pool.append((nkw, cid))

    # Longest keywords first so "экстренная экг" beats shorter keywords
    kw_pairs.sort(key=lambda x: len(x[0]), reverse=True)

    def match(title, explicit_cid=""):
        ecid = clean(explicit_cid)
        if ecid and ecid in by_id:
            return ecid, "id"
        nt = norm_title(title)
        if not nt:
            return None, ""
        if nt in title_index:
            return title_index[nt], "exact"
        for kw, cid in kw_pairs:
            if kw in nt:
                return cid, f"keyword:{kw}"
        best_cid, best_ratio = None, 0.0
        for candidate, cid in fuzzy_pool:
            if len(candidate) < 6:
                continue
            ratio = difflib.SequenceMatcher(None, nt, candidate).ratio()
            if ratio > best_ratio:
                best_ratio = ratio
                best_cid = cid
        if best_ratio >= 0.80 and best_cid:
            return best_cid, f"fuzzy:{best_ratio:.2f}"
        return None, ""

    return by_id, match


def infer_base_year(month_seq, today):
    """Determine the starting year of the first row in schedule_new.csv.
    Handles year rollover cleanly (e.g., Sep-Dec 2026 followed by Jan 2027,
    and also viewing that same sheet in Jan-Feb 2027).
    """
    if not month_seq:
        return today.year
    wraps = 0
    prev = month_seq[0]
    for m in month_seq[1:]:
        if m < prev:
            wraps += 1
        prev = m
    if wraps >= 1:
        # Sheet crosses New Year (e.g. Sep..Dec -> Jan..Feb)
        if today.month <= 6 and month_seq[0] >= 7:
            return today.year - 1
        return today.year
    # No wrap in sheet
    if today.month >= 10 and max(month_seq) <= 3:
        return today.year + 1
    if today.month <= 3 and min(month_seq) >= 10:
        return today.year - 1
    return today.year


def load_xlsx_rich_descriptions(xlsx_path):
    """Extract rich-text (bold -> [[B]]..[[/B]], italic -> [[I]]..[[/I]]) from column D
    (description) of schedule_new.xlsx, keyed by 1-based Excel row number.
    Uses only Python stdlib (zipfile + ElementTree).
    """
    if not os.path.exists(xlsx_path):
        return {}
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    out = {}
    try:
        with zipfile.ZipFile(xlsx_path) as z:
            ss = []
            if "xl/sharedStrings.xml" in z.namelist():
                root = ET.fromstring(z.read("xl/sharedStrings.xml"))
                for si in root.findall("m:si", ns):
                    runs = si.findall("m:r", ns)
                    if runs:
                        # Merge consecutive runs with identical (bold, italic) flags
                        merged = []
                        for r in runs:
                            rpr = r.find("m:rPr", ns)
                            b = rpr is not None and rpr.find("m:b", ns) is not None
                            it = rpr is not None and rpr.find("m:i", ns) is not None
                            t_el = r.find("m:t", ns)
                            txt = (t_el.text or "") if t_el is not None else ""
                            if not txt:
                                continue
                            if merged and merged[-1][0] == b and merged[-1][1] == it:
                                merged[-1][2] += txt
                            else:
                                merged.append([b, it, txt])
                        parts = []
                        for b, it, txt in merged:
                            if not b and not it:
                                parts.append(txt)
                                continue
                            # Wrap per line so line-based rendering never splits a tag across lines
                            lines = txt.split("\n")
                            wrapped = []
                            for ln in lines:
                                if not ln.strip():
                                    wrapped.append(ln)
                                    continue
                                lead = re.match(r"^[ \t]*", ln).group(0)
                                trail = re.search(r"[ \t]*$", ln).group(0)
                                core = ln.strip()
                                if b and it:
                                    wrapped.append(f"{lead}[[B]][[I]]{core}[[/I]][[/B]]{trail}")
                                elif b:
                                    wrapped.append(f"{lead}[[B]]{core}[[/B]]{trail}")
                                else:
                                    wrapped.append(f"{lead}[[I]]{core}[[/I]]{trail}")
                            parts.append("\n".join(wrapped))
                        ss.append("".join(parts))
                    else:
                        t_el = si.find("m:t", ns)
                        ss.append((t_el.text or "") if t_el is not None else "")

            sheet_name = "xl/worksheets/sheet1.xml"
            if sheet_name not in z.namelist():
                return {}
            sheet = ET.fromstring(z.read(sheet_name))
            # Find which column header is 'description' on row 1 (default 'D')
            desc_col = "D"
            for row in sheet.findall("m:sheetData/m:row", ns):
                rnum = int(row.attrib.get("r", "0"))
                for c in row.findall("m:c", ns):
                    col = re.match(r"[A-Z]+", c.attrib.get("r", "")).group(0)
                    t = c.attrib.get("t")
                    v = c.find("m:v", ns)
                    val = ""
                    if t == "s" and v is not None and v.text is not None:
                        idx = int(v.text)
                        val = ss[idx] if idx < len(ss) else ""
                    elif t == "inlineStr":
                        val = "".join(x.text or "" for x in c.findall(".//m:t", ns))
                    elif v is not None:
                        val = v.text or ""
                    if rnum == 1 and clean(val).lower() == "description":
                        desc_col = col
                    elif rnum >= 2 and col == desc_col and ("[[B]]" in val or "[[I]]" in val):
                        out[rnum] = val
    except Exception as e:
        print("xlsx rich-text parse skipped:", e)
    return out


def parse_schedule_csv(path, catalog, today, xlsx_path=None):
    """Parse _original/schedule_new.csv into intakes grouped by course ID,
    enriching descriptions with bold/italic formatting from schedule_new.xlsx when present,
    plus auto-created courses for any completely new unrecognized titles,
    plus structured warnings for validation/logging.
    """
    warnings = []
    by_id, match_course = build_matcher(catalog)
    auto_courses = {}
    rich_descs = load_xlsx_rich_descriptions(xlsx_path) if xlsx_path else {}

    with open(path, encoding="utf-8-sig") as fh:
        raw_rows = list(csv.DictReader(fh))

    # Pass 1: resolve month cell inheritance BEFORE skipping nameless draft rows!
    resolved_rows = []
    last_month_raw = ""
    last_month_inherited_num = None
    month_sequence = []

    for row_idx, r in enumerate(raw_rows, start=2):
        cell_month = clean(r.get("month"))
        if cell_month and not is_na(cell_month):
            last_month_raw = cell_month
            mnums = month_range_nums(cell_month)
            own_default_mon = mnums[0] if mnums else None
            # Rows below a range like "Октябрь - Ноябрь" without their own month
            # inherit the END month ("Ноябрь"), not the start month ("Октябрь")!
            last_month_inherited_num = mnums[-1] if mnums else last_month_inherited_num
            row_month_nums = mnums
            row_explicit_year = explicit_year_in(cell_month)
        else:
            own_default_mon = last_month_inherited_num
            row_month_nums = [last_month_inherited_num] if last_month_inherited_num else []
            row_explicit_year = explicit_year_in(last_month_raw)

        if row_month_nums:
            month_sequence.append(row_month_nums[0])

        title = clean(r.get("course name"))
        if not title or is_na(title):
            if any(clean(r.get(k)) for k in ("date", "prof name", "price (Тенге)")):
                warnings.append(
                    f"row {row_idx}: пропущена строка без названия курса "
                    f"(month={last_month_raw!r}, date={clean(r.get('date'))!r})"
                )
            continue

        resolved_rows.append({
            "row_idx": row_idx,
            "raw": r,
            "title": title,
            "month_label": last_month_raw,
            "default_mon": own_default_mon,
            "explicit_year": row_explicit_year,
        })

    # Pass 2: assign year with rollover tracking across resolved rows
    base_year = infer_base_year(month_sequence, today)
    cur_year = base_year
    prev_anchor_mon = None

    intakes_by_cid = {}
    sid_n = 0

    for item in resolved_rows:
        row_idx = item["row_idx"]
        r = item["raw"]
        title = item["title"]
        default_mon = item["default_mon"]
        explicit_yr = item["explicit_year"]

        if explicit_yr:
            cur_year = explicit_yr
        elif default_mon is not None:
            if prev_anchor_mon is not None and default_mon < prev_anchor_mon:
                cur_year += 1
            prev_anchor_mon = default_mon

        explicit_cid = r.get("course_id") or r.get("ID Курса") or r.get("id") or ""
        cid, how = match_course(title, explicit_cid)
        if how.startswith("fuzzy:"):
            warnings.append(f"row {row_idx}: нечёткое совпадение {title!r} -> {cid} ({how})")

        if not cid:
            # Never silently drop a brand-new course from the sheet!
            slug = slugify(title)
            short_h = hashlib.sha1(norm_title(title).encode("utf-8")).hexdigest()[:4].upper()
            cid = f"AUTO-{short_h}"
            if cid not in auto_courses:
                auto_courses[cid] = {
                    "id": cid,
                    "slug": slug,
                    "title": {"ru": title, "kk": title, "en": title},
                    "format": parse_format(r.get("format"), "online"),
                    "can_record": True,
                    "record_status": "available",
                    "default_price": norm_price(r.get("price (Тенге)")),
                    "default_hours": na(r.get("credits")),
                    "default_teacher": norm_teacher(r.get("prof name")),
                    "default_desc": tr_desc(r.get("description")),
                    "last_known_date": "",
                    "keywords": [norm_title(title)],
                }
                warnings.append(
                    f"row {row_idx}: новый курс вне catalog.json опубликован автоматически как {cid}: {title!r}"
                )

        cinfo = by_id.get(cid) or auto_courses[cid]
        fmt = parse_format(r.get("format"), cinfo.get("format", "online"))
        tmap, tdefault = parse_time_map(r.get("time"))
        teacher = norm_teacher(r.get("prof name")) or cinfo.get("default_teacher", "")
        price = norm_price(r.get("price (Тенге)")) or cinfo.get("default_price", "")
        hours = na(r.get("credits")) or cinfo.get("default_hours", "")

        raw_desc = na_ml(rich_descs.get(row_idx) or r.get("description"))
        # Preserve K002's detailed multi-module curriculum when sheet only has short intro
        if cid == "К002" and "Модуль ABPM" not in raw_desc:
            desc = dict(cinfo.get("default_desc") or {"ru": "", "kk": "", "en": ""})
        elif raw_desc:
            desc = tr_desc(raw_desc)
            # If sheet RU matches catalog RU, reuse catalog's KK/EN translations too
            cat_desc = cinfo.get("default_desc") or {}
            if desc["kk"] == desc["ru"] and cat_desc.get("kk") and cat_desc.get("kk") != cat_desc.get("ru"):
                if norm_title(raw_desc[:120]) == norm_title(cat_desc.get("ru", "")[:120]):
                    desc = dict(cat_desc)
        else:
            desc = dict(cinfo.get("default_desc") or {"ru": "", "kk": "", "en": ""})

        ctitle = cinfo["title"]
        days = parse_day_list(r.get("date"))
        sessions = []
        intake_dates = []
        row_mon_prev = default_mon

        for day, mon_ov, yr_ov in days:
            mnum = mon_ov or default_mon
            if not mnum or not (1 <= day <= 31):
                warnings.append(f"row {row_idx}: некорректная дата day={day}, mon={mnum} в {title!r}")
                continue
            if yr_ov:
                ynum = yr_ov
            else:
                ynum = cur_year
                # Handle Dec -> Jan within a single row (e.g. '28 (дек)\n04 (янв)')
                if row_mon_prev is not None and mnum < row_mon_prev and (row_mon_prev - mnum) >= 6:
                    ynum = cur_year + 1
                row_mon_prev = mnum
            try:
                dt = datetime.date(ynum, mnum, day)
            except ValueError:
                warnings.append(f"row {row_idx}: несуществующая дата {day:02d}.{mnum:02d}.{ynum} в {title!r}")
                continue

            sid_n += 1
            tm = tmap.get(day, tdefault)
            ds = f"{dt.day:02d}.{dt.month:02d}.{dt.year}" + (f" - {tm}" if tm else "")
            iso = dt.isoformat()
            intake_dates.append(iso)
            sessions.append({
                "sid": f"Н{sid_n:03d}",
                "kind": "Обычный",
                "title": dict(ctitle),
                "desc": desc,
                "teacher": teacher,
                "hours": hours,
                "dates": ds,
                "iso": iso,
                "price": price,
                "module_price": "",
                "month": item["month_label"],
            })

        if not sessions:
            warnings.append(f"row {row_idx}: не удалось распознать даты в {title!r} (date={r.get('date')!r})")
            continue

        sessions.sort(key=lambda s: s["iso"])
        intakes_by_cid.setdefault(cid, []).append({
            "row_idx": row_idx,
            "first_iso": min(intake_dates),
            "last_iso": max(intake_dates),
            "fmt": fmt,
            "hours": hours,
            "price": price,
            "teacher": teacher,
            "desc": desc,
            "sessions": sessions,
        })

    return intakes_by_cid, list(auto_courses.values()), warnings


def build_teachers():
    path = os.path.join(ORIG, "teachers.csv")
    with open(path, encoding="utf-8-sig") as fh:
        teachers_csv = list(csv.DictReader(fh))
    photo_renames = {
        "img/Зурдунова.jpeg": "teacher-zhurdunova.jpg",
        "img/Лещинская-Попова.jpeg": "teacher-leshinskaya.jpg",
        "img/Халикназарова Дилафруз Муратжановна.jpeg": "teacher-khaliknazarova.jpg",
        "img/Хахазова Карлыгаш Болатовна.jpeg": "teacher-khakhazova.jpg",
        "img/Азим Саида Юсуфовна.jpeg": "teacher-azimova.jpg",
    }
    teachers = []
    for t in teachers_csv:
        if not clean(t.get("name")) or not clean(t.get("photo")):
            continue
        photo = photo_renames.get(clean(t["photo"]), os.path.basename(clean(t["photo"])))
        tid = clean(t["id"])
        tname = clean(t["name"])
        teachers.append({
            "id": tid,
            "name": tr_name(tname),
            "spec": tr_teacher_field(tid, "spec", na(t["spec"])),
            "work": tr_teacher_field(tid, "work", na(t["work"])),
            "exp": tr_teacher_field(tid, "exp", na(t["exp"])),
            "photo": "../assets/img/" + photo,
            "about": tr_teacher_field(tid, "about", clean_ml(t["about"])),
        })
    # Clean, balanced order: Founder first, then core cardiology/FD faculty, then specialist lecturers
    order = {"2": 0, "3": 1, "5": 2, "4": 3, "13": 4, "6": 5, "1": 6, "12": 7}
    teachers.sort(key=lambda x: (order.get(x["id"], 99), x["id"]))
    return teachers


def build_courses(today=None):
    today = today or datetime.date.today()
    today_iso = today.isoformat()

    catalog = load_catalog()
    sched_path = os.path.join(ORIG, "schedule_new.csv")
    xlsx_path = os.path.join(ORIG, "schedule_new.xlsx")
    intakes_by_cid, auto_courses, warnings = (
        parse_schedule_csv(sched_path, catalog, today, xlsx_path=xlsx_path)
        if os.path.exists(sched_path)
        else ({}, [], ["_original/schedule_new.csv не найден"])
    )

    all_catalog = catalog + auto_courses
    courses = []

    for cinfo in all_catalog:
        cid = cinfo["id"]
        ctitle = cinfo["title"]
        intakes = intakes_by_cid.get(cid, [])

        # Separate upcoming intakes (any date >= today) from past intakes
        upcoming = [it for it in intakes if it["last_iso"] >= today_iso]
        past = [it for it in intakes if it["last_iso"] < today_iso]

        upcoming.sort(key=lambda it: it["first_iso"])
        past.sort(key=lambda it: it["last_iso"], reverse=True)

        if upcoming:
            # Active course: expose ONLY upcoming stream(s) — never stale past flows!
            sessions = []
            for it in upcoming:
                for s in it["sessions"]:
                    s_clean = {k: v for k, v in s.items() if k != "iso"}
                    sessions.append(s_clean)
            next_date = upcoming[0]["first_iso"]
            latest = max(it["last_iso"] for it in upcoming)
            fmt = upcoming[0]["fmt"] or cinfo["format"]
            is_archived = False
        else:
            # Archived / on-demand course: NO schedule dates! Single clean program entry.
            latest_past = past[0] if past else None
            price = (latest_past["price"] if latest_past and latest_past["price"] else "") or cinfo.get("default_price", "")
            hours = (latest_past["hours"] if latest_past and latest_past["hours"] else "") or cinfo.get("default_hours", "")
            teacher = (latest_past["teacher"] if latest_past and latest_past["teacher"] else "") or cinfo.get("default_teacher", "")
            desc = (latest_past["desc"] if latest_past and (latest_past["desc"] or {}).get("ru") else None) or cinfo.get("default_desc") or {"ru": "", "kk": "", "en": ""}
            fmt = (latest_past["fmt"] if latest_past else None) or cinfo["format"]
            next_date = ""
            latest = (latest_past["last_iso"] if latest_past else "") or cinfo.get("last_known_date", "")
            is_archived = True
            sessions = [{
                "sid": f"ARC-{cid}",
                "kind": "Обычный",
                "title": dict(ctitle),
                "desc": desc,
                "teacher": teacher,
                "hours": hours,
                "dates": "",
                "price": price,
                "module_price": "",
                "month": "",
            }]

        courses.append({
            "id": cid,
            "slug": cinfo["slug"],
            "title": ctitle,
            "format": fmt,
            "cover": "zaglushka",
            "next_date": next_date,
            "latest": latest,
            "open": False,
            "archived": is_archived,
            "can_record": bool(cinfo.get("can_record", True)),
            "record_status": cinfo.get("record_status", "available"),
            "sessions": sessions,
        })

    active = [c for c in courses if not c["archived"]]
    archived = [c for c in courses if c["archived"]]
    # Active: nearest upcoming start date FIRST
    active.sort(key=lambda c: (c["next_date"] or "9999-99-99", c["latest"] or "9999-99-99"))
    # Archived: most recently held course FIRST
    archived.sort(key=lambda c: c["latest"] or "", reverse=True)
    return active + archived, warnings


def build_site():
    return {
        "name": "Doctrine",
        "tagline": {
            "ru": "глубокие знания от сердца к сердцу",
            "kk": "жүректен жүрекке терең білім",
            "en": "deep knowledge from heart to heart",
        },
        "form_url": FORM_URL,
        "whatsapp": WHATSAPP,
        "instagram": INSTAGRAM,
        "phone": "+7 777 035 73 45",
        "email": "doctrine.kz@gmail.com",
        "address": {"ru": "г. Алматы", "kk": "Алматы қ.", "en": "Almaty"},
        "bin": "210140019512",
        "founder": {
            "name": {
                "ru": "Лещинская-Попова Инна Евгеньевна",
                "kk": "Лещинская-Попова Инна Евгеньевна",
                "en": "Inna Leshinskaya-Popova",
            },
            "role": {
                "ru": "Основатель и идейный лидер центра, врач-кардиолог, 20 лет в обучении врачей",
                "kk": "Орталықтың негізін қалаушы, кардиолог дәрігер, дәрігерлерді оқытудағы 20 жылдық тәжірибе",
                "en": "Founder of the centre, cardiologist, 20 years in physician training",
            },
        },
    }


def fetch_reviews():
    try:
        import subprocess
        base = "https://doctrine-kz-default-rtdb.europe-west1.firebasedatabase.app"
        out = os.path.join(OUT, "reviews.json")
        main = json.loads(subprocess.check_output(
            ["curl", "-skL", base + "/mainReviews.json"], timeout=20
        ).decode("utf-8") or "null") or {}
        items = []
        for v in main.values():
            items.append({
                "name": clean(v.get("name")),
                "course": clean(v.get("course")),
                "text": clean(v.get("text")),
                "date": v.get("date") or 0,
            })
        items = [x for x in items if x["text"]]
        items.sort(key=lambda x: x["date"], reverse=True)
        with open(out, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=1)
        print(f"reviews={len(items)}")
    except Exception as e:
        print("reviews fetch skipped:", e)


def main():
    courses, warnings = build_courses()
    teachers = build_teachers()
    site = build_site()

    with open(os.path.join(OUT, "courses.json"), "w", encoding="utf-8") as f:
        json.dump(courses, f, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, "teachers.json"), "w", encoding="utf-8") as f:
        json.dump(teachers, f, ensure_ascii=False, indent=1)
    with open(os.path.join(OUT, "site.json"), "w", encoding="utf-8") as f:
        json.dump(site, f, ensure_ascii=False, indent=1)

    fetch_reviews()

    active_n = sum(1 for c in courses if not c["archived"])
    arch_n = sum(1 for c in courses if c["archived"])
    sess_n = sum(len(c["sessions"]) for c in courses)
    print(f"courses={len(courses)} (active={active_n}, archived={arch_n}) teachers={len(teachers)} sessions={sess_n}")
    for w in warnings:
        print(f"[WARN] {w}")


if __name__ == "__main__":
    main()
