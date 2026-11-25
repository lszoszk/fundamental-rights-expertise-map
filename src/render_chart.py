"""Chart of the research output of UAM and INP PAN in FRA thematic areas.
All numbers are computed from franet_expertise_summary_v2.json (output of analyze_franet_expertise.py);
nothing is hard-coded. Naming follows the offer (UAM, INP PAN)."""
import html, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SUMMARY = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "summary.json"
OUT_SVG = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "figures" / "expertise_coverage.svg"
d = json.load(open(SUMMARY, encoding='utf-8'))
m, areas = d['meta'], sorted(d['areas'], key=lambda a: -a['pubs_total'])

SHORT = {  # short display labels for sub-topics (keys = labels in the summary)
    'human rights law, NHRI & Ombudsman': 'Human rights law, NHRI & Ombudsman',
    'ECHR & ECtHR': 'ECHR/ECtHR', 'UN treaties, NPM & torture prevention': 'UN treaties & NPM',
    'EU Charter & EU fundamental rights': 'EU Charter',
    'rule of law & judicial independence': 'Rule of law & courts', 'electoral rights, memory laws & democracy': 'Memory laws & democracy',
    'civic space, CSOs & protest rights': 'Civic space & CSOs', 'freedoms of expression, assembly & media': 'Expression, assembly & media',
    'asylum, refugees & protection': 'Asylum & refugees', 'borders, non-refoulement & pushbacks': 'Borders & non-refoulement',
    "returns, detention & migrants' rights": 'Returns & detention', 'internal security & counterterrorism': 'Internal security',
    'migration law, Pact & integration': 'Migration law & Pact',
    "gender-based violence & women's rights": "GBV & women's rights", 'disability & CRPD': 'Disability/CRPD',
    'non-discrimination': 'Non-discrimination', 'LGBTIQ+': 'LGBTIQ+', 'racism, xenophobia & minorities/Roma': 'Racism & Roma',
    'equal treatment & gender equality': 'Equal treatment', 'workplace harassment & mobbing': 'Mobbing',
    'AI, AI Act, algorithmic governance & neurorights': 'AI & AI Act', 'GDPR, data protection & privacy': 'GDPR & data protection',
    'DSA, digital platforms & disinformation': 'DSA & platforms', 'surveillance, cybercrime & digital rights': 'Surveillance & cybercrime',
    'procedural safeguards, detention & EAW': 'Procedural safeguards & EAW', 'access to justice, fair trial & legal aid': 'Access to justice',
    'e-evidence & digitalisation of justice': 'E-evidence', 'detention conditions, ill-treatment & trafficking': 'Ill-treatment & trafficking',
    "victims' rights & restorative justice": "Victims' rights",
    'poverty, exclusion, housing & homelessness': 'Housing & poverty', 'labour rights, unions & whistleblowers': 'Labour rights',
    'socio-economic rights & Social Charter': 'Social Charter', 'health, education, patients & older people': 'Health & older people',
    'child protection, juvenile justice & migrant children': 'Child protection & juvenile justice', "children's rights & CRC": 'CRC',
    'children online, cyberbullying & protection': 'Children online',
    'hate speech & hate crime': 'Hate speech & hate crime', 'antisemitism, anti-Muslim & online hate': 'Antisemitism & online hate',
    'business & human rights, CSDDD & forced labour': 'Business & human rights', 'climate/environmental rights & just transition': 'Climate & just transition',
}
BADGES = {'A5_migration_sec': 'Scenario 1', 'A1_nondiscrim': 'Scenario 2'}

NAVY, TEAL, GOLD, LAW, SOC = '#0F2B5B', '#2A85A6', '#D99B26', '#1E4D8C', '#3D9970'
CARD, ALT, BORDER, DARK, MID, MUTE = '#F4F7FB', '#F8FAFC', '#DCE4EE', '#14213D', '#475569', '#64748B'
FONT = 'Helvetica Neue, Helvetica, Arial, sans-serif'
W, H = 1120, 740
e = html.escape
L = [f'<rect width="{W}" height="{H}" fill="#FFFFFF"/>', f'<rect width="{W}" height="6" fill="{NAVY}"/>', f'<rect x="780" width="{W-780}" height="6" fill="{GOLD}"/>',
     f'<text x="34" y="38" font-family="{FONT}" font-size="19.5" font-weight="700" fill="{NAVY}">Research output of the consortium in FRA thematic areas, {m["period"].replace("-", "–")}</text>',
     f'<text x="34" y="58" font-family="{FONT}" font-size="11.5" fill="{MID}">Adam Mickiewicz University in Poznań (UAM, group leader) and Institute of Law Studies, Polish Academy of Sciences (INP PAN, group member)</text>']

law_r, soc_r = m['researchers_with_law_discipline'], m['researchers_other_disciplines']
covered = sum(1 for a in areas if a['pubs_total'] > 0)
smallest = min(areas, key=lambda a: a['pubs_total'])
kpis = [(f"{m['total_fr_pubs']}", 'Publications on fundamental rights', f"UAM {m['total_fr_uam']} · INP PAN {m['total_fr_inp']} · joint {m['total_fr_both']}"),
        (f"{m['unique_fr_researchers_total']}", 'Researchers with such publications', f"{law_r} law · {soc_r} social sciences & humanities"),
        (f"{m['projects_in_scope']['fr_matched']}", 'Research projects (POL-on)', 'active or completed in the period'),
        (f"{covered} / {len(areas)}", 'Thematic areas with in-house output', f"smallest area: {smallest['pubs_total']} publications")]
for i, (v, lb, sub) in enumerate(kpis):
    x = 34 + i * 267
    L += [f'<rect x="{x}" y="72" width="251" height="64" rx="6" fill="{CARD}" stroke="{BORDER}"/>',
          f'<rect x="{x}" y="72" width="4" height="64" rx="2" fill="{[NAVY, TEAL, NAVY, GOLD][i]}"/>',
          f'<text x="{x+15}" y="99" font-family="{FONT}" font-size="22" font-weight="700" fill="{NAVY}">{e(v)}</text>',
          f'<text x="{x+15}" y="115" font-family="{FONT}" font-size="11" font-weight="600" fill="{DARK}">{e(lb)}</text>',
          f'<text x="{x+15}" y="128" font-family="{FONT}" font-size="9.3" fill="{MUTE}">{e(sub)}</text>']

bx, bmax, hy = 468, 278, 162
for dx, col, lab in [(0, NAVY, 'UAM'), (62, TEAL, 'INP PAN'), (140, GOLD, 'Joint')]:
    L += [f'<rect x="{bx+dx}" y="{hy-10}" width="11" height="10" rx="2" fill="{col}"/>', f'<text x="{bx+dx+16}" y="{hy-1}" font-family="{FONT}" font-size="10.2" font-weight="600" fill="{DARK}">{lab}</text>']
L += [f'<rect x="814" y="{hy-10}" width="10" height="10" rx="2" fill="{LAW}"/>', f'<text x="828" y="{hy-1}" font-family="{FONT}" font-size="10" fill="{MID}">Law</text>',
      f'<rect x="858" y="{hy-10}" width="10" height="10" rx="2" fill="{SOC}"/>', f'<text x="872" y="{hy-1}" font-family="{FONT}" font-size="10" fill="{MID}">Social sci.</text>']
cy = 184
L += [f'<line x1="34" y1="{cy+6}" x2="{W-34}" y2="{cy+6}" stroke="{NAVY}" stroke-width="1.5"/>',
      f'<text x="38" y="{cy}" font-family="{FONT}" font-size="10.8" font-weight="700" fill="{NAVY}">THEMATIC AREA AND MAIN SUB-TOPICS (PUBLICATIONS)</text>',
      f'<text x="{bx}" y="{cy}" font-family="{FONT}" font-size="10.8" font-weight="700" fill="{NAVY}">PUBLICATIONS</text>',
      f'<text x="852" y="{cy}" text-anchor="middle" font-family="{FONT}" font-size="10.2" font-weight="700" fill="{NAVY}">LAW / SOC. SCI.</text>',
      f'<text x="958" y="{cy}" text-anchor="middle" font-family="{FONT}" font-size="10.2" font-weight="700" fill="{NAVY}">RESEARCHERS</text>',
      f'<text x="1046" y="{cy}" text-anchor="middle" font-family="{FONT}" font-size="10.2" font-weight="700" fill="{NAVY}">PROJECTS</text>']
sy, rh = 194, 48
mx = max(a['pubs_total'] for a in areas)
for t in (50, 100, 150):
    if t < mx:
        gx = bx + t / mx * bmax
        L.append(f'<line x1="{gx:.1f}" y1="{sy}" x2="{gx:.1f}" y2="{sy+len(areas)*rh}" stroke="#E6ECF3" stroke-dasharray="3,3"/>')
for i, a in enumerate(areas):
    ry = sy + i * rh
    if i % 2: L.append(f'<rect x="34" y="{ry}" width="{W-68}" height="{rh}" fill="{ALT}"/>')
    L.append(f'<line x1="34" y1="{ry+rh}" x2="{W-34}" y2="{ry+rh}" stroke="#EEF2F6"/>')
    L.append(f'<text x="40" y="{ry+20}" font-family="{FONT}" font-size="11.8" font-weight="700" fill="{DARK}">{e(a["name"])}</text>')
    if a['code'] in BADGES:
        L += [f'<rect x="378" y="{ry+8}" width="74" height="15" rx="7.5" fill="#FEF3C7"/>',
              f'<text x="415" y="{ry+18.5}" text-anchor="middle" font-family="{FONT}" font-size="8.8" font-weight="700" fill="#92400E">{BADGES[a["code"]]}</text>']
    sub_txt = ''
    for k, v in sorted(a['subtopics'].items(), key=lambda kv: -kv[1]):
        nxt = (sub_txt + ' · ' if sub_txt else '') + f'{SHORT.get(k, k)} ({v})'
        if len(nxt) > 90: break
        sub_txt = nxt
    L.append(f'<text x="40" y="{ry+37}" font-family="{FONT}" font-size="9.0" fill="{MUTE}">{e(sub_txt)}</text>')
    uo, io, bo = a['pubs_uam'] - a['pubs_both'], a['pubs_inp'] - a['pubs_both'], a['pubs_both']
    wu, wi, wb = uo / mx * bmax, io / mx * bmax, (max(bo / mx * bmax, 3.0) if bo else 0)
    by = ry + 13
    L.append(f'<rect x="{bx}" y="{by}" width="{wu:.1f}" height="21" rx="2" fill="{NAVY}"/>')
    if wi: L.append(f'<rect x="{bx+wu:.1f}" y="{by}" width="{wi:.1f}" height="21" rx="2" fill="{TEAL}"/>')
    if wb: L.append(f'<rect x="{bx+wu+wi:.1f}" y="{by}" width="{wb:.1f}" height="21" rx="1" fill="{GOLD}"/>')
    if wu >= 24: L.append(f'<text x="{bx+wu/2:.1f}" y="{by+14.5}" text-anchor="middle" font-family="{FONT}" font-size="9.8" font-weight="600" fill="#FFFFFF">{uo}</text>')
    if wi >= 22: L.append(f'<text x="{bx+wu+wi/2:.1f}" y="{by+14.5}" text-anchor="middle" font-family="{FONT}" font-size="9.8" font-weight="600" fill="#FFFFFF">{io}</text>')
    L.append(f'<text x="{bx+wu+wi+wb+8:.1f}" y="{by+15}" font-family="{FONT}" font-size="12" font-weight="700" fill="{NAVY}">{a["pubs_total"]}</text>')
    den = max(a['pubs_law'] + a['pubs_social'] + a['pubs_interdisc'], 1)
    lw = a['pubs_law'] / den * 80
    pl = round(100 * a['pubs_law'] / den)
    L += [f'<rect x="812" y="{ry+14}" width="{lw:.1f}" height="8" rx="1.5" fill="{LAW}"/>',
          f'<rect x="{812+lw:.1f}" y="{ry+14}" width="{80-lw:.1f}" height="8" rx="1.5" fill="{SOC}"/>',
          f'<text x="852" y="{ry+35}" text-anchor="middle" font-family="{FONT}" font-size="9.4" fill="{MID}">{pl}% / {100-pl}%</text>',
          f'<rect x="936" y="{ry+12}" width="44" height="23" rx="11.5" fill="#EBF2FA"/>',
          f'<text x="958" y="{ry+27.5}" text-anchor="middle" font-family="{FONT}" font-size="12" font-weight="700" fill="{NAVY}">{a["researchers_total"]}</text>',
          f'<text x="1046" y="{ry+27.5}" text-anchor="middle" font-family="{FONT}" font-size="12" font-weight="600" fill="{DARK}">{a["projects_total"]}</text>']
fy = sy + len(areas) * rh + 18
s = m['sources']
L += [f'<line x1="34" y1="{fy-10}" x2="{W-34}" y2="{fy-10}" stroke="{BORDER}"/>',
      f'<text x="34" y="{fy+4}" font-family="{FONT}" font-size="9.3" fill="{MUTE}"><tspan font-weight="700" fill="{MID}">Sources and method:</tspan> POL-on/RAD-on, OpenAlex and Scopus; {m["total_corpus_in_scope"]:,} works deduplicated by DOI or title and year; bilingual (PL/EN) keyword taxonomy based on section 1 of the Technical</text>',
      f'<text x="34" y="{fy+18}" font-family="{FONT}" font-size="9.3" fill="{MUTE}">Specifications (Annex A, Part 2), FRA Single Programming Document 2026–2028 and the tender scenarios. Counted: works by researchers of UAM or INP PAN after manual review ({m["dropped_manual_review"]} works excluded).</text>',
      f'<text x="34" y="{fy+32}" font-family="{FONT}" font-size="9.3" fill="{MUTE}">A work may count in more than one area; researchers and projects are counted once per area. Law/social sciences: share of publications by discipline of the authors.</text>']
OUT_SVG.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">\n' + '\n'.join(L) + '\n</svg>', encoding='utf-8')
print('saved', OUT_SVG)
