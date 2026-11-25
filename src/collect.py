"""Downloads the raw data (POL-on/RAD-on open data, OpenAlex) and extracts local UAM exports.
Raw data contain personal data of staff (names) and licensed Scopus metadata: they stay in data/ and are not published."""
import json
import os
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
import requests
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT_DIR = Path(os.environ.get("FREM_DATA_DIR", ROOT / "data"))
OUT_DIR.mkdir(parents=True, exist_ok=True)

INP_UUID = "e4059d4a-c713-487c-aeb1-a2f4e0ff4e87"
UAM_UUID = "9eec5244-9085-4de9-9ad9-a77b7ad693bc"
INP_OA_ID = "I4210126334"
UAM_OA_ID = "I59411706"

UAM_DISCIPLINES = [
    "nauki prawne",
    "nauki socjologiczne",
    "pedagogika",
    "nauki o polityce i administracji",
    "nauki o kulturze i religii",
]

SESSION = requests.Session()
SESSION.headers.update({"User-Agent": "fundamental-rights-expertise-map/1.0"})
if os.environ.get("OPENALEX_MAILTO"):  # optional contact for the OpenAlex polite pool, set by the user
    SESSION.params = {"mailto": os.environ["OPENALEX_MAILTO"]}

def get_json(url, params=None, retries=4):
    for attempt in range(retries):
        try:
            r = SESSION.get(url, params=params, timeout=25)
            if r.status_code == 200:
                return r.json()
            if r.status_code in (429, 500, 502, 503, 504):
                time.sleep(1.5 * (attempt + 1))
                continue
            print(f"WARN HTTP {r.status_code} for {url} {params}")
            return None
        except Exception as e:
            time.sleep(1.5 * (attempt + 1))
            if attempt == retries - 1:
                print(f"ERR {e} for {url} {params}")
    return None

def paginate_radon(endpoint, base_params, max_pages=100):
    results = []
    params = dict(base_params)
    params["resultNumbers"] = 100
    token = None
    for page in range(max_pages):
        if token:
            params["token"] = token
        d = get_json(endpoint, params=params)
        if not d:
            break
        batch = d.get("results") or []
        results.extend(batch)
        token = d.get("pagination", {}).get("token")
        if not token or len(batch) < 100:
            break
    return results

def fetch_employees():
    print("1. Fetching RAD-on employees...")
    inp_emps = paginate_radon(
        "https://radon.nauka.gov.pl/opendata/polon/employees",
        {"employingInstitutionUuid": INP_UUID},
    )
    print(f"   INP PAN employees fetched: {len(inp_emps)}")

    uam_by_id = {}
    for disc in UAM_DISCIPLINES:
        emps = paginate_radon(
            "https://radon.nauka.gov.pl/opendata/polon/employees",
            {"employingInstitutionUuid": UAM_UUID, "disciplineName": disc},
        )
        print(f"   UAM [{disc}]: {len(emps)}")
        for e in emps:
            eid = e.get("id")
            if eid not in uam_by_id:
                e["_queried_disciplines"] = [disc]
                uam_by_id[eid] = e
            else:
                uam_by_id[eid]["_queried_disciplines"].append(disc)
    uam_emps = list(uam_by_id.values())
    print(f"   UAM unique employees across 5 disciplines: {len(uam_emps)}")

    with open(OUT_DIR / "radon_employees_inp.json", "w") as f:
        json.dump(inp_emps, f, ensure_ascii=False)
    with open(OUT_DIR / "radon_employees_uam.json", "w") as f:
        json.dump(uam_emps, f, ensure_ascii=False)
    return inp_emps, uam_emps

def extract_emp_summary(emp, target_uuid):
    pd_data = emp.get("personalData") or {}
    fn = (pd_data.get("firstName") or "").strip()
    ln = (pd_data.get("lastName") or "").strip()
    active = False
    discs = []
    for em in emp.get("employments") or []:
        if em.get("employingInstitutionUuid") == target_uuid:
            if not em.get("endDate"):
                active = True
            dd = em.get("declaredDisciplines") or {}
            if dd.get("firstDisciplineName"):
                discs.append(dd["firstDisciplineName"])
            if dd.get("secondDisciplineName"):
                discs.append(dd["secondDisciplineName"])
    return {
        "id": emp.get("id"),
        "firstName": fn,
        "lastName": ln,
        "active": active,
        "disciplines": sorted(set(discs)),
        "queried_disciplines": emp.get("_queried_disciplines", []),
    }

def fetch_pubs_for_person(person_info, target_uuid, inst_label):
    fn, ln = person_info["firstName"], person_info["lastName"]
    if not fn or not ln:
        return []
    pubs = paginate_radon(
        "https://radon.nauka.gov.pl/opendata/polon/publications",
        {"firstName": fn, "lastName": ln, "yearFrom": 2021, "yearTo": 2026},
        max_pages=10,
    )
    matched = []
    for p in pubs:
        affs = p.get("affiliations") or []
        inst_aff_names = []
        ok = False
        for a in affs:
            if a.get("uuid") == target_uuid or a.get("rootUuid") == target_uuid or a.get("parentUuid") == target_uuid:
                ok = True
                if a.get("name"):
                    inst_aff_names.append(a["name"])
        if ok:
            matched.append((p, inst_label, person_info["id"], person_info["disciplines"], sorted(set(inst_aff_names))))
    return matched

def fetch_all_radon_publications(inp_emps, uam_emps):
    print("2. Fetching RAD-on publications (2021-2026) for INP PAN & UAM researchers...")
    inp_summaries = [extract_emp_summary(e, INP_UUID) for e in inp_emps]
    uam_summaries = [extract_emp_summary(e, UAM_UUID) for e in uam_emps]

    # Deduplicate person queries by (firstName, lastName, inst)
    tasks = []
    seen_q = set()
    for p in inp_summaries:
        key = ("INP PAN", p["firstName"].lower(), p["lastName"].lower())
        if key not in seen_q:
            seen_q.add(key)
            tasks.append((p, INP_UUID, "INP PAN"))
    for p in uam_summaries:
        key = ("UAM", p["firstName"].lower(), p["lastName"].lower())
        if key not in seen_q:
            seen_q.add(key)
            tasks.append((p, UAM_UUID, "UAM"))

    print(f"   Total researcher queries: {len(tasks)}")
    pubs_by_obj = {}
    done = 0
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = [ex.submit(fetch_pubs_for_person, p, uuid, label) for p, uuid, label in tasks]
        for fut in as_completed(futs):
            done += 1
            if done % 100 == 0 or done == len(tasks):
                print(f"   Progress: {done}/{len(tasks)} researchers (unique pubs so far: {len(pubs_by_obj)})")
            res = fut.result()
            for pub, inst_label, pid, discs, aff_names in res:
                oid = pub.get("objectId") or f"{pub.get('title')}_{pub.get('year')}"
                if oid not in pubs_by_obj:
                    pubs_by_obj[oid] = {
                        "objectId": oid,
                        "title": pub.get("title"),
                        "otherTitles": pub.get("otherTitles") or [],
                        "year": pub.get("year"),
                        "type": pub.get("type"),
                        "typeName": pub.get("typeName"),
                        "mainLanguage": pub.get("mainLanguage"),
                        "doi": pub.get("doi"),
                        "isbn": pub.get("isbn"),
                        "keywords": pub.get("keywords") or [],
                        "abstracts": pub.get("abstracts") or [],
                        "journal": (pub.get("journal") or {}).get("title") if isinstance(pub.get("journal"), dict) else None,
                        "book": (pub.get("book") or {}).get("title") if isinstance(pub.get("book"), dict) else None,
                        "institutions": set(),
                        "uam_units": set(),
                        "matched_employee_ids": set(),
                        "matched_disciplines": set(),
                        "authors_list": [
                            f"{(a.get('name') or '').strip()} {(a.get('lastName') or '').strip()}".strip()
                            for a in (pub.get("authors") or [])
                        ],
                    }
                rec = pubs_by_obj[oid]
                rec["institutions"].add(inst_label)
                if inst_label == "UAM":
                    for an in aff_names:
                        rec["uam_units"].add(an)
                rec["matched_employee_ids"].add(f"{inst_label}:{pid}")
                for d in discs:
                    rec["matched_disciplines"].add(f"{inst_label}:{d}")

    out_list = []
    for rec in pubs_by_obj.values():
        rec["institutions"] = sorted(rec["institutions"])
        rec["uam_units"] = sorted(rec["uam_units"])
        rec["matched_employee_ids"] = sorted(rec["matched_employee_ids"])
        rec["matched_disciplines"] = sorted(rec["matched_disciplines"])
        out_list.append(rec)

    print(f"   Total unique RAD-on publications (2021-2026) collected: {len(out_list)}")
    with open(OUT_DIR / "radon_publications_2021_2026.json", "w") as f:
        json.dump(out_list, f, ensure_ascii=False)
    return out_list

def fetch_radon_projects():
    print("3. Fetching RAD-on projects for INP PAN and UAM...")
    inp_proj = paginate_radon(
        "https://radon.nauka.gov.pl/opendata/polon/projects",
        {"entityShowingAchievementsUuid": INP_UUID},
        max_pages=20,
    )
    print(f"   INP PAN projects: {len(inp_proj)}")

    uam_proj_by_id = {}
    for disc in UAM_DISCIPLINES:
        ps = paginate_radon(
            "https://radon.nauka.gov.pl/opendata/polon/projects",
            {"entityShowingAchievementsUuid": UAM_UUID, "disciplineName": disc},
            max_pages=20,
        )
        print(f"   UAM projects [{disc}]: {len(ps)}")
        for p in ps:
            uam_proj_by_id[p.get("projectUuid")] = p
    uam_proj = list(uam_proj_by_id.values())
    print(f"   UAM unique projects across 5 disciplines: {len(uam_proj)}")

    with open(OUT_DIR / "radon_projects_inp.json", "w") as f:
        json.dump(inp_proj, f, ensure_ascii=False)
    with open(OUT_DIR / "radon_projects_uam.json", "w") as f:
        json.dump(uam_proj, f, ensure_ascii=False)

def reconstruct_abstract(inv_idx):
    if not inv_idx or not isinstance(inv_idx, dict):
        return ""
    pos_word = []
    for w, positions in inv_idx.items():
        for pos in positions:
            pos_word.append((pos, w))
    pos_word.sort()
    return " ".join(w for _, w in pos_word)

def fetch_openalex_inp():
    print("4. Fetching OpenAlex works (2021-2026) for INP PAN...")
    works = []
    cursor = "*"
    while cursor:
        d = get_json(
            "https://api.openalex.org/works",
            params={
                "filter": f"authorships.institutions.id:{INP_OA_ID},publication_year:2021-2026",
                "per-page": 200,
                "cursor": cursor,
                "select": "id,doi,title,publication_year,type,language,primary_topic,topics,keywords,abstract_inverted_index,authorships,primary_location",
            },
        )
        if not d:
            break
        batch = d.get("results") or []
        for w in batch:
            inp_authors = []
            for au in w.get("authorships") or []:
                inst_ids = [i.get("id", "") for i in (au.get("institutions") or [])]
                if any(INP_OA_ID in iid for iid in inst_ids):
                    inp_authors.append((au.get("author") or {}).get("display_name") or "")
            works.append({
                "id": w.get("id"),
                "doi": w.get("doi"),
                "title": w.get("title"),
                "year": w.get("publication_year"),
                "type": w.get("type"),
                "language": w.get("language"),
                "abstract": reconstruct_abstract(w.get("abstract_inverted_index")),
                "keywords": [k.get("display_name") for k in (w.get("keywords") or []) if k.get("display_name")],
                "topics": [t.get("display_name") for t in (w.get("topics") or []) if t.get("display_name")],
                "primary_topic": (w.get("primary_topic") or {}).get("display_name"),
                "source": ((w.get("primary_location") or {}).get("source") or {}).get("display_name"),
                "inp_authors": inp_authors,
                "all_authors": [(au.get("author") or {}).get("display_name") or "" for au in (w.get("authorships") or [])],
            })
        cursor = (d.get("meta") or {}).get("next_cursor")
        if not batch:
            break
    print(f"   OpenAlex INP PAN works (2021-2026): {len(works)}")
    with open(OUT_DIR / "openalex_inp_2021_2026.json", "w") as f:
        json.dump(works, f, ensure_ascii=False)

def extract_local_uam_scopus_and_openalex():
    print("5. Extracting local UAM Scopus (2021-2026) and OpenAlex (2021-2026) subsets...")
    sc = os.environ.get("FREM_SCOPUS_XLSX")  # institutional SciVal/Scopus export (licensed, not distributed)
    if not sc or not Path(sc).exists():
        print("   FREM_SCOPUS_XLSX not set: skipping the Scopus layer")
        pd.DataFrame(columns=["Title", "Year", "DOI", "Authors"]).to_csv(OUT_DIR / "uam_scopus_2021_2026.csv", index=False)
    else:
        _extract_scopus(Path(sc))
    oa = os.environ.get("FREM_UAM_OPENALEX_CSV")  # local OpenAlex snapshot for UAM (CSV export)
    if not oa or not Path(oa).exists():
        print("   FREM_UAM_OPENALEX_CSV not set: skipping UAM abstract enrichment")
        pd.DataFrame(columns=["id", "doi", "display_name", "abstract", "publication_year"]).to_csv(OUT_DIR / "uam_openalex_2021_2026.csv", index=False)
    else:
        _extract_openalex(Path(oa))


def _extract_scopus(sc_path):
    # Inspect header row first (SciVal exports often have metadata rows above header!)
    df_raw = pd.read_excel(sc_path)
    if "Title" not in df_raw.columns:
        # find header row
        for idx in range(min(25, len(df_raw))):
            row_vals = [str(x) for x in df_raw.iloc[idx].tolist()]
            if "Title" in row_vals and "Year" in row_vals:
                df_raw.columns = df_raw.iloc[idx]
                df_raw = df_raw.iloc[idx + 1:].reset_index(drop=True)
                break
    df_raw["Year_num"] = pd.to_numeric(df_raw["Year"], errors="coerce")
    df_sc = df_raw[df_raw["Year_num"].between(2021, 2026)].copy()
    keep_cols = [c for c in [
        "Title", "Authors", "Scopus Author Ids", "Year", "Scopus Source title",
        "Language", "Abstract", "DOI", "Publication type", "EID",
        "All Science Journal Classification (ASJC) field name",
        "All Science Journal Classification (ASJC) code",
        "Topic Cluster name", "Topic name", "Sustainable Development Goals (2025)",
        "Policy citations", "Citations"
    ] if c in df_sc.columns]
    df_sc[keep_cols].to_csv(OUT_DIR / "uam_scopus_2021_2026.csv", index=False)
    print(f"   UAM Scopus 2021-2026 rows saved: {len(df_sc)}")



def _extract_openalex(oa_path):
    chunks = []
    for ch in pd.read_csv(oa_path, chunksize=10000, low_memory=False):
        ch["yr"] = pd.to_numeric(ch["publication_year"], errors="coerce")
        sub = ch[ch["yr"].between(2021, 2026)][
            [c for c in ["id", "doi", "display_name", "abstract", "publication_year", "type", "language", "primary_topic.display_name", "primary_location.source.display_name", "authorships.author.display_name"] if c in ch.columns]
        ]
        chunks.append(sub)
    df_oa = pd.concat(chunks, ignore_index=True)
    df_oa.to_csv(OUT_DIR / "uam_openalex_2021_2026.csv", index=False)
    print(f"   UAM OpenAlex 2021-2026 rows saved: {len(df_oa)}")

if __name__ == "__main__":
    t0 = time.time()
    inp_emps, uam_emps = fetch_employees()
    fetch_all_radon_publications(inp_emps, uam_emps)
    fetch_radon_projects()
    fetch_openalex_inp()
    extract_local_uam_scopus_and_openalex()
    print(f"DONE in {time.time() - t0:.1f}s")
