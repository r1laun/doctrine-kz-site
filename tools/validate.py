"""Data & site sanity validator. Runs before committing/deploying in CI and update.sh.
Exit code != 0 blocks broken deploys to doctrine.kz.
Run: python3 tools/validate.py
"""
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = os.path.join(ROOT, "docs")
DATA = os.path.join(DOCS, "data")

BAD_LITERALS = ("n/e", "n\\e", "n/a", "врач-блогер16", "группыы", "\u200e", "\u200f")


def main():
    errors = []
    warnings = []

    courses_path = os.path.join(DATA, "courses.json")
    teachers_path = os.path.join(DATA, "teachers.json")
    if not os.path.exists(courses_path):
        print("FATAL: docs/data/courses.json missing")
        return 1

    courses = json.load(open(courses_path, encoding="utf-8"))
    teachers = json.load(open(teachers_path, encoding="utf-8"))

    if len(courses) < 10:
        errors.append(f"Too few courses: {len(courses)}")
    if len(teachers) < 5:
        errors.append(f"Too few teachers: {len(teachers)}")

    seen_ids = set()
    seen_slugs = set()
    active_count = 0

    for c in courses:
        cid = c.get("id", "")
        slug = c.get("slug", "")
        if not cid or cid in seen_ids:
            errors.append(f"Duplicate or empty course id: {cid!r}")
        seen_ids.add(cid)
        if not slug or slug in seen_slugs:
            errors.append(f"Duplicate or empty slug: {slug!r} ({cid})")
        seen_slugs.add(slug)

        if not c.get("archived"):
            active_count += 1
            if not c.get("next_date"):
                errors.append(f"Active course {cid} missing next_date")
            if not c.get("sessions"):
                errors.append(f"Active course {cid} has 0 sessions")
            for s in c.get("sessions", []):
                if not s.get("dates"):
                    errors.append(f"Active course {cid} session {s.get('sid')} missing dates")
        else:
            # Archived/recorded courses must NEVER carry schedule dates
            for s in c.get("sessions", []):
                if (s.get("dates") or "").strip():
                    errors.append(f"Archived course {cid} still has schedule dates: {s.get('dates')!r}")

        # Check for leaked placeholder/garbage values
        blob = json.dumps(c, ensure_ascii=False).lower()
        for bad in BAD_LITERALS:
            if bad in blob:
                if bad in ("n/e", "n\\e", "n/a"):
                    # Avoid false positives inside words like "online/en"
                    if re.search(r'(?:^|["\s])' + re.escape(bad) + r'(?:$|["\s])', blob):
                        errors.append(f"Course {cid} contains placeholder token {bad!r}")
                else:
                    errors.append(f"Course {cid} contains dirty token {bad!r}")

        if cid.startswith("AUTO-"):
            warnings.append(f"Auto-generated course {cid} ({c['title']['ru']!r}) — add to _original/catalog.json for KK/EN translations")

    if active_count == 0:
        warnings.append("0 active upcoming courses (verify if schedule_new.csv truly has no upcoming dates)")

    # Verify all teacher photos exist
    for t in teachers:
        photo = t.get("photo", "")
        if photo.startswith("../"):
            p = os.path.join(DOCS, photo[3:])
            if not os.path.exists(p):
                errors.append(f"Missing teacher photo: {p}")

    # Verify essential HTML files exist and are non-empty (if already built)
    for lang in ("ru", "kk", "en"):
        for page in ("index.html", "schedule.html", "course.html", "teachers.html", "cabinet.html", "conference.html"):
            p = os.path.join(DOCS, lang, page)
            if os.path.exists(p) and os.path.getsize(p) < 500:
                errors.append(f"Suspiciously small HTML page: {p}")

    print(f"validate: courses={len(courses)} (active={active_count}), teachers={len(teachers)}, warnings={len(warnings)}, errors={len(errors)}")
    for w in warnings:
        print(f"  [WARN] {w}")
    for e in errors:
        print(f"  [ERROR] {e}")

    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
