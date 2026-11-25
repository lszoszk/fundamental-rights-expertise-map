"""Mapping of fundamental-rights research output of Adam Mickiewicz University in Poznań (UAM)
and the Institute of Law Studies of the Polish Academy of Sciences (INP PAN), 2021–2026.

Pipeline: collect.py (downloads) -> analyze.py (this file) -> render_chart.py.
Variant B: only works linked to at least one researcher of the two institutions are counted,
after the manual review in config/review_overrides.csv. Outputs contain no personal data.
Original version written with Antigravity (25.11.2026); revised and verified with Claude Code.
"""
import csv
import hashlib
import json
import os
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_DIR = Path(os.environ.get("FREM_DATA_DIR", ROOT / "data"))      # raw downloads (not in the repository)
OUT_DIR = Path(os.environ.get("FREM_RESULTS_DIR", ROOT / "results"))  # aggregated, anonymised outputs

# Sentence-bounded helper: match within same sentence (max N chars, no period/question/exclamation)
S60 = r"[^.?!;\n]{0,60}"
S40 = r"[^.?!;\n]{0,40}"

# 10 FRA Thematic Areas (1-to-1 aligned with Annex A Part 2 §1 + SPD 2026-2028 + Scenarios 1 & 2 + Annex 4)
FRA_AREAS = [
    (
        "A1_nondiscrim",
        "Non-discrimination, equality & diversity",
        "SPD C",
        "Annex A §1(1), Scen. 2, Annex 4",
        [
            (r"\b(non-?discrimination|anti-?discrimination|niedyskryminacj\w*|antydyskryminacyj\w*|zakaz\w* dyskryminacj\w*|dyskryminacj\w*" + S40 + r"(zatrudnieni\w*|prac\w*|p[łl]c\w*|ras\w*|wieku|niepe[łl]nosprawn\w*|orientacj\w*|mniejszo[sś]\w*|kobiet|prawn\w*|praw\w*|tsue|etpc|s[ąa]d\w*|unij\w*|ue|polsc\w*|polsk\w*))\b", "non-discrimination"),
            (r"\b(equal treatment|r[oó]wne\w* traktowani\w*|r[oó]wno[sś][cć]\w* (p[łl]ci|w zatrudnieniu|wobec prawa|szans)|gender equality|equality bod(y|ies)|organ\w* ds\. r[oó]wnego|dyrektyw\w* work-?life balance)\b", "equal treatment & gender equality"),
            (r"\b(lgbt\w*|sexual orientation|orientacj\w* seksualn\w*|gender identity|to[żz]samo[sś][cć]\w* p[łl]ciow\w*|transgender|transp[łl]ciow\w*|homophobi\w*|homofobi\w*|same-?sex|zwi[ąa]zk\w* jednop[łl]ciow\w*|ustaleni\w* p[łl]ci|os[oó]b\w* niebinarn\w*)\b", "LGBTIQ+"),
            (r"\b(racis[mt]\w*|rasiz[mw]\w*|xenophobi\w*|ksenofobi\w*|roma (inclusion|people|community|minorit\w*)|romowie|romsk\w* (mniejszo[sś]\w*|spo[łl]eczno[sś]\w*)|national and ethnic minorit\w*|mniejszo[sś][cć]\w* (etniczn\w*|narodow\w*)" + S40 + r"(praw\w*|ochron\w*|polsk\w*|europ\w*|dyskryminacj\w*|r[oó]wno[sś]\w*))\b", "racism, xenophobia & minorities/Roma"),
            (r"\b(violence against women|przemoc\w* wobec kobiet|przemoc\w* domow\w*|domestic violence|gender-?based violence|przemoc\w* ze wzgl[ęe]du na p[łl]e[ćc]|istanbul convention|konwencj\w* stambulsk\w*|grevio|reproductive rights|praw\w* reprodukcyjn\w*|prawa reprodukcyjn\w*|decriminali[sz]ation of abortion|dekryminalizacj\w* aborcj\w*|prawo do aborcj\w*|prawa kobiet|women'?s rights)\b", "gender-based violence & women's rights"),
            (r"\b(persons? with disabilit\w*|people with disabilit\w*|os[oó]b\w* z niepe[łl]nosprawno[sś]ci\w*|os[oó]b\w* niepe[łl]nosprawn\w*|niepe[łl]nosprawno[sś][cć]\w*" + S40 + r"(praw\w*|w[łl][ąa]cz\w*|inkluzj\w*|edukacj\w*|dost[ęe]pno[sś]\w*|zatrudnieni\w*|instytucj\w*|opiek\w*)|crpd|konwencj\w* o prawach os[oó]b niepe[łl]nosprawn\w*|ubezw[łl]asnowolnieni\w*)\b", "disability & CRPD"),
            (r"\b(harassment at work|mobbing\w*|molestowani\w* (seksualn\w*|w pracy|w miejscu pracy)|workplace discrimination|sexual harassment)\b", "workplace harassment & mobbing"),
        ],
    ),
    (
        "A2_charter_hr",
        "EU Charter & international human rights",
        "SPD A",
        "Annex A §1(2), Annex 4",
        [
            (r"\b(charter of fundamental rights|kart\w* praw podstawowych|fundamental rights agency|fra\b" + S40 + r"(fundamental rights|agency|eu|vienna)|eu fundamental rights|praw\w* podstawow\w* (unii europejskiej|ue|w prawie|w polsce|w orzecznictwie)|ochrona praw podstawowych|fundamental rights protection)\b", "EU Charter & EU fundamental rights"),
            (r"\b(european convention on human rights|europejsk\w* konwencj\w* praw cz[łl]owieka|ecthr|etpcz|etpc|european court of human rights|europejsk\w* trybuna[łl]\w* praw cz[łl]owieka|strasbourg (court|case-?law|jurisprudence))\b", "ECHR & ECtHR"),
            (r"\b(human rights treat(y|ies)|traktat\w* praw cz[łl]owieka|un human rights|praw\w* cz[łl]owieka (onz|w systemie onz)|komitet\w* praw cz[łl]owieka|treaty bod(y|ies)|icescr|iccpr|cedaw|opcat|national preventive mechanism|kmpt|krajow\w* mechanizm\w* prewencji tortur)\b", "UN treaties, NPM & torture prevention"),
            (r"\b(national human rights institution\w*|nhri|ombuds(man|person)\w*|rzecznik\w* praw obywatelskich|human rights protection|ochrona praw cz[łl]owieka|ochrony praw cz[łl]owieka|prawa cz[łl]owieka|praw cz[łl]owieka|human rights law|mi[ęe]dzynarodow\w* praw\w* praw cz[łl]owieka|fundamental rights|wolno[sś]ci i praw\w* cz[łl]owieka|bezpo[sś]rednie stosowanie konstytucji)\b", "human rights law, NHRI & Ombudsman"),
        ],
    ),
    (
        "A3_civic_rol",
        "Civic space, democracy & rule of law",
        "SPD B",
        "Annex A §1(3–4), Annex 4",
        [
            (r"\b(civic space|przestrze[ńn]\w* obywatelsk\w*|civil society (organi[sz]ation\w*|actor\w*|activis\w*|movement\w*)|spo[łl]ecze[ńn]stw\w* obywatelski\w*|organizacj\w* pozarz[ąa]dow\w*|slapp\b|strategic lawsuits against public participation|protest\w*" + S40 + r"(policing|rights|freedom|assembly|praw\w*|wolno[sś]\w*))\b", "civic space, CSOs & protest rights"),
            (r"\b(rule of law|praworz[ąa]dno[sś][cć]\w*|pa[ńn]stw\w* praw\w*" + S40 + r"(kryzys|demokracj|s[ąa]d|konstytuc|ue|unij|praw)|judicial independence|niezawis[łl]o[sś][cć]\w* s[ęe]dzi\w*|niezale[żz]no[sś][cć]\w* s[ąa]d\w*|democratic backsliding|illiberal (democracy|constitutionalism|populism|state|regime)|constitutional crisis|kryzys\w* konstytucyjn\w*|constitutional (court|tribunal)" + S40 + r"(crisis|rule of law|cjeu|tsue|independence|backsliding|eu law|primacy)|trybuna[łl]\w* konstytucyjn\w*" + S40 + r"(kryzys|praworz[ąa]dno[sś]|tsue|niezale[żz]no[sś]|prawa cz[łl]owieka|wolno[sś]ci))\b", "rule of law & judicial independence"),
            (r"\b(freedom of (expression|speech|assembly|association|the press|media)|wolno[sś][cć]\w* (s[łl]owa|wypowiedzi|zgromadze[ńn]|zrzeszania|medi[oó]w|prasy)|media freedom|media pluralism|journalists?" + S40 + r"(safety|protection|threat|harassment|violence)|ochrona dziennikarzy)\b", "freedoms of expression, assembly & media"),
            (r"\b(memory law\w*|praw\w* pami[ęe]ci|polityk\w* pami[ęe]ci|electoral (rights|integrity|law|process|equality)|praw\w* wyborcz\w*|participatory democracy|demokracj\w* partycypacyjn\w*|militant democracy|neo-?militant democracy)\b", "electoral rights, memory laws & democracy"),
        ],
    ),
    (
        "A4_justice",
        "Justice, victims' rights & procedural safeguards",
        "SPD D",
        "Annex A §1(4), §3",
        [
            (r"\b(access to justice|dost[ęe]p\w* do wymiaru sprawiedliwo[sś]ci|prawo do s[ąa]du|fair trial|rzeteln\w* proces\w*|legal aid|pomoc\w* prawn\w* z urz[ęe]du|nieodp[łl]atn\w* pomoc\w* prawn\w*)\b", "access to justice, fair trial & legal aid"),
            (r"\b(victims?'? rights|praw\w* ofiar|ofiar\w* przest[ęe]pstw\w*|pokrzywdzon\w* w procesie|crime victims?|victim support|wsparcie ofiar|secondary victimi[sz]ation|wt[oó]rn\w* wiktymizacj\w*|restorative justice|sprawiedliwo[sś][cć]\w* naprawcz\w*)\b", "victims' rights & restorative justice"),
            (r"\b(presumption of innocence|domniemani\w* niewinno[sś]ci|pre-?trial detention|tymczasow\w* aresztowani\w*|alternatives to detention|european arrest warrant|europejski\w* nakaz\w* aresztowania|procedural (rights|safeguards|guarantees)|gwarancj\w* procesow\w*|prawo do obrony|right to defence|right of access to a lawyer|confiscation" + S40 + r"(rights|criminal|eu|directive)|konfiskat\w* rozszerzon\w*)\b", "procedural safeguards, detention & EAW"),
            (r"\b(electronic evidence|e-?evidence|dowod\w* elektroniczn\w*|digitali[sz]ation of justice|cyfryzacj\w* wymiaru sprawiedliwo[sś]ci|ai in (the )?(judiciary|courts|justice|criminal)|sztuczn\w* inteligencj\w* w (wymiarze sprawiedliwo[sś]ci|s[ąa]dach|procesie karnym)|judicial cooperation in criminal|wsp[oó][łl]prac\w* s[ąa]dow\w* w sprawach karnych)\b", "e-evidence & digitalisation of justice"),
            (r"\b(prisoner\w* rights|praw\w* wi[ęe][źz]ni[oó]w|praw\w* osadzonych|detainee\w* rights|prohibition of torture|zakaz\w* tortur|prewencj\w* tortur|inhuman or degrading|nieludzk\w* lub poni[żz]aj[ąa]c\w*|police (violence|misconduct|brutality)|przemoc\w* policji|human trafficking|trafficking in human beings|handel lud[źz]mi|handlu lud[źz]mi)\b", "detention conditions, ill-treatment & trafficking"),
        ],
    ),
    (
        "A5_migration_sec",
        "Migration, asylum, borders & internal security",
        "SPD E",
        "Annex A §1(7), Scen. 1, Annex 4",
        [
            (r"\b(asylum|azyl\w*|ochrona mi[ęe]dzynarodow\w*|international protection|refugee\w*|uchod[źz]c\w*|temporary protection|ochrona czasow\w*|displaced persons?)\b", "asylum, refugees & protection"),
            (r"\b(external border\w*|granic\w* zewn[ęe]trzn\w*|border management|zarz[ąa]dzani\w* granic\w*|border (control|surveillance|monitoring|pushback|regime|crisis)|push-?back\w*|non-?refoulement|schengen borders? code|frontex|belarus\w* border|granic\w* polsko-?bia[łl]orusk\w*|stra[żz]\w* graniczn\w*)\b", "borders, non-refoulement & pushbacks"),
            (r"\b(return directive|return regulation|dyrektyw\w* powrotow\w*|system\w* powrot[oó]w|readmission|readmisj\w*|deportation\w*|deportacj\w*|expulsion|wydaleni\w* cudzoziemc\w*|immigration detention|detencj\w* (administracyjn\w* )?cudzoziemc\w*|strze[żz]on\w* o[sś]rodk\w* dla cudzoziemc\w*|irregular migra\w*|undocumented migra\w*|migrant\w* rights|praw\w* migrant\w*|praw\w* cudzoziemc\w*|ochrona cudzoziemc\w*|ustaw\w* o cudzoziemcach)\b", "returns, detention & migrants' rights"),
            (r"\b(migration law|prawo migracyjn\w*|migracj\w* przymusow\w*|forced migration|pact on migration|pakt\w* o migracji|screening regulation|migrant integration|integracj\w* (migrant\w*|uchod[źz]c\w*|cudzoziemc\w*)|migracj\w* (z ukrainy|ukrai[ńn]sk\w*|humanitarn\w*|nieregularn\w*))\b", "migration law, Pact & integration"),
            (r"\b(counter-?terrorism|antyterrory\w*|terroryzm\w*" + S40 + r"(praw\w*|wolno[sś]\w*|bezpiecze[ńn]stw\w*)|internal security" + S40 + r"(rights|privacy|surveillance|fundamental)|bezpiecze[ńn]stw\w* wewn[ęe]trzn\w*" + S40 + r"(praw\w*|wolno[sś]\w*)|state of emergency|stan\w* wyj[ąa]tkow\w*)\b", "internal security & counterterrorism"),
        ],
    ),
    (
        "A6_tech_ai_data",
        "New technologies, AI, data protection & platforms",
        "SPD F",
        "Annex A §1(5), §2, Annex 4",
        [
            (r"\b(ai act|akt\w* w sprawie sztucznej inteligencji|artificial intelligence" + S60 + r"(law|regulat\w*|rights|ethic\w*|governance|bias|discriminat\w*|liability|legal|policy|human rights|fundamental rights|public administration|court|justice)|sztuczn\w* inteligencj\w*" + S60 + r"(praw\w*|regulacj\w*|etyk\w*|odpowiedzialno[sś]\w*|dyskryminacj\w*|administracj\w*|s[ąa]d\w*|cz[łl]owiek\w*)|algorithmic (bias|discriminat\w*|decision|governance|accountability)|zautomatyzowan\w* podejmowani\w* decyzji|neurorights|neuropraw\w*|neurotechnolog\w*)\b", "AI, AI Act, algorithmic governance & neurorights"),
            (r"\b(gdpr|rodo|data protection|ochrona danych osobowych|ochron[ęey]\w* danych osobowych|personal data|dane osobowe|danych osobowych|privacy (law|rights|protection)|right to privacy|prawo do prywatno[sś]ci|prawa do prywatno[sś]ci|law enforcement directive|dyrektyw\w* policyjn\w*|data governance|data solidarity)\b", "GDPR, data protection & privacy"),
            (r"\b(digital services act|digital markets act|akt\w* o us[łl]ugach cyfrowych|platform regulation|regulacj\w* platform|digital platform\w*" + S40 + r"(law|rights|governance|content|moderat\w*|regulacj\w*|market)|digital single market|jednolit\w* rynk\w* cyfrow\w*|content moderation|moderacj\w* tre[sś]ci|illegal content online|disinformation" + S40 + r"(law|platform|media|online|democra|eu|poland|rights|regul)|dezinformacj\w*" + S40 + r"(praw\w*|platform\w*|medi\w*|demokracj\w*|regulacj\w*|sieci|internet))\b", "DSA, digital platforms & disinformation"),
            (r"\b(surveillance (technolog\w*|law|state|mass)|inwigilacj\w*|pegasus|biometric\w*" + S40 + r"(data|surveillance|rights|recognition|law)|cybercrime|cyberprzest[ęe]pczo[sś]\w*|cybersecurity" + S40 + r"(law|rights|policy|eu|directive)|budapest convention|digital rights|prawa cyfrowe)\b", "surveillance, cybercrime & digital rights"),
        ],
    ),
    (
        "A7_socioecon",
        "Socio-economic rights & vulnerable groups",
        "SPD A/C/G",
        "Annex A §1(6), §3, Annex 4",
        [
            (r"\b(socio-?economic rights|prawa (spo[łl]eczn\w*|socjaln\w*|ekonomiczn\w* i spo[łl]eczn\w*)|social rights|economic, social and cultural rights|european social charter|europejsk\w* kart\w* spo[łl]eczn\w*)\b", "socio-economic rights & Social Charter"),
            (r"\b(poverty" + S40 + r"(social|exclusion|policy|rights|inequalit|child|eu|poland|energy|housing)|ub[oó]stw\w*|social exclusion|wykluczeni\w* spo[łl]eczn\w*|homeless\w*|bezdomno[sś]\w*|housing (crisis|rights|affordab\w*|exclusion|inequalit\w*)|social housing|right to housing|kryzys\w* mieszkaniow\w*|prawo do mieszkania|prawa do mieszkania|prawa mieszkaniow\w*)\b", "poverty, exclusion, housing & homelessness"),
            (r"\b(labour rights|labor rights|praw\w* pracownic\w*|collective bargaining|trade union\w*|zwi[ąa]zk\w* zawodow\w*|platform work\w*|praca platformow\w*|precarious work|migrant worker\w*" + S40 + r"(exploit\w*|rights|labour|labor|protect)|wyzysk\w* pracownik\w*|whistleblow\w*|sygnalist\w*)\b", "labour rights, unions & whistleblowers"),
            (r"\b(right to (health|healthcare|education|science)|prawo do (ochrony zdrowia|edukacji|nauki)|patients?'? rights|praw\w* pacjent\w*|older (people|persons|adults)" + S40 + r"(rights|digital|exclusion|care|ageis\w*|public services)|os[oó]b\w* starszych" + S40 + r"(praw\w*|wykluczeni\w*|cyfrow\w*|dyskryminacj\w*)|ageism|age discrimination|dyskryminacj\w* ze wzgl[ęe]du na wiek)\b", "health, education, patients & older people"),
        ],
    ),
    (
        "A8_hate",
        "Hate crime & hate speech",
        "SPD C",
        "Annex A §1(8), §3",
        [
            (r"\b(hate speech|mow\w* nienawi[sś]ci|mowy nienawi[sś]ci|hate crime\w*|przest[ęe]pstw\w* z nienawi[sś]ci|przest[ęe]pczo[sś]\w* z nienawi[sś]ci)\b", "hate speech & hate crime"),
            (r"\b(anti-?semiti\w*|antysemityzm\w*|islamophobi\w*|islamofobi\w*|anti-?muslim|incitement to hatred|nawo[łl]ywani\w* do nienawi[sś]ci|sexist hate|cyber-?hate|online hate|hejt\w* w sieci)\b", "antisemitism, anti-Muslim & online hate"),
        ],
    ),
    (
        "A9_child",
        "Rights of the child",
        "SPD A",
        "Annex A §1(9), §3, Annex 4",
        [
            (r"\b(rights of the child|children'?s rights|child rights|prawa dziecka|praw dziecka|prawami dziecka|convention on the rights of the child|konwencj\w* o prawach dziecka|best interests? of the child|dobro dziecka|dobra dziecka)\b", "children's rights & CRC"),
            (r"\b(child protection|ochrona dzieci|ochrony dzieci|child-?friendly justice|wymiar sprawiedliwo[sś]ci przyjazny dzieciom|juvenile justice|juvenile offender\w*|nieletni\w*" + S40 + r"(proces\w*|praw\w*|odpowiedzialno[sś]\w*|gwarancj\w*|s[ąa]d\w*)|children deprived of liberty|detention of (migrant )?children|detencj\w* dzieci|unaccompanied (minors?|children)|ma[łl]oletni\w* bez opieki|displaced children|migrant children|dzieci uchod[źz]cz\w*|dzieci migranck\w*)\b", "child protection, juvenile justice & migrant children"),
            (r"\b((cyberbullying|cyberprzemoc\w*)" + S60 + r"(child\w*|youth|adolescen\w*|school\w*|student\w*|pupil\w*|minor\w*|teen\w*|dziec\w*|m[łl]odzie[żz]\w*|szko[łl]\w*|uczni\w*)|(child\w*|youth|adolescen\w*|school\w*|dziec\w*|m[łl]odzie[żz]\w*)" + S60 + r"(cyberbullying|cyberprzemoc\w*)|eu kids online|children online|dzieci w sieci|bezpiecze[ńn]stw\w* dzieci (w sieci|online)|online safety" + S40 + r"(child|minor|youth)|harmful content" + S40 + r"(child|minor)|child abuse|przemoc\w* wobec dzieci|krzywdzeni\w* dzieci|child labour|praca dzieci)\b", "children online, cyberbullying & protection"),
        ],
    ),
    (
        "A10_biz_env",
        "Business, environment & sustainability rights",
        "SPD G",
        "Annex A §1(10), §3",
        [
            (r"\b(business and human rights|biznes\w* i praw\w* cz[łl]owieka|human rights due diligence|nale[żz]yt\w* staranno[sś][cć]\w*" + S40 + r"(praw\w*|zr[oó]wnowa[żz]|csddd|przedsi[ęe]biorstw)|csddd|corporate sustainability due diligence|ungp\w*|forced labour|forced labor|praca przymusow\w*|pracy przymusow\w*|supply chain\w*" + S40 + r"(human rights|due diligence|labour|labor))\b", "business & human rights, CSDDD & forced labour"),
            (r"\b(climate litigation|litygacj\w* klimatyczn\w*|spory klimatyczn\w*|climate (justice|rights)|sprawiedliwo[sś][cć]\w* klimatyczn\w*|environmental (rights|justice|human rights)|praw\w* do (czystego )?[sś]rodowiska|just transition|sprawiedliw\w* transformacj\w*|green transition" + S40 + r"(rights|social|housing|justice)|energy poverty|ub[oó]stw\w* energetyczn\w*|esg" + S40 + r"(human rights|fundamental rights|social rights|due diligence|praw\w* cz[łl]owieka))\b", "climate/environmental rights & just transition"),
        ],
    ),
]

COMPILED_AREAS = [
    (code, name, spd, annex, [(re.compile(pat, re.IGNORECASE), lbl) for pat, lbl in pats])
    for code, name, spd, annex, pats in FRA_AREAS
]

# Historical / non-contemporary exclusion patterns (for titles only, to avoid WWII / 19th-century / biology noise)
HISTORICAL_OR_BIO_NOISE = re.compile(
    r"\b(primate|thanatology|poultry|veterinary|mice|rodent|holocaust|nazi|occupation|upper silesia|1939|1945|1918|1967–1968|1968|world war|second world war|first world war|ii wojn\w* [sś]wiatow|łambinowice|silesia.*19|poznan students.*19|antiquity|medieval|middle ages|roman law|prawo rzymskie|19th century|xix wiek|xviii wiek|ancient greece|ancient rome|siberia.*ethnic|tibetan refugees|indian slum|sahrawi|literary history|novel of|postdigital collective memory)\b",
    re.IGNORECASE,
)

# Strict Scopus ASJC allow-list for UAM records not already matched in RAD-on
STRICT_SCOPUS_ASJC = {
    "law",
    "sociology and political science",
    "political science and international relations",
    "education",
    "gender studies",
    "public administration",
    "demography",
    "industrial relations",
    "social sciences (miscellaneous)",
    "general social sciences",
    "communication",
    "urban studies",
}

def norm_text(s):
    if not s or isinstance(s, float):
        return ""
    return str(s).strip()

def norm_doi(doi):
    if not doi or isinstance(doi, float):
        return ""
    d = str(doi).strip().lower()
    d = re.sub(r"^https?://(dx\.)?doi\.org/", "", d)
    d = d.strip().rstrip(".")
    return d if "/" in d else ""

def norm_title(t):
    if not t or isinstance(t, float):
        return ""
    t = unicodedata.normalize("NFKD", str(t).lower())
    t = "".join(ch for ch in t if not unicodedata.combining(ch))
    t = re.sub(r"[^a-z0-9]+", "", t)
    return t[:100]

def extract_radon_abstracts(abs_field):
    if not abs_field:
        return ""
    if isinstance(abs_field, str):
        return abs_field
    if isinstance(abs_field, list):
        parts = []
        for item in abs_field:
            if isinstance(item, dict):
                parts.append(norm_text(item.get("text") or item.get("value") or ""))
            elif isinstance(item, str):
                parts.append(item)
        return " ".join(parts)
    if isinstance(abs_field, dict):
        return " ".join(str(v) for v in abs_field.values() if v)
    return ""

def extract_radon_keywords(kw_field):
    if not kw_field:
        return []
    out = []
    if isinstance(kw_field, list):
        for item in kw_field:
            if isinstance(item, dict):
                val = item.get("value") or item.get("keyword") or item.get("name") or ""
                if val:
                    out.append(str(val).strip())
            elif isinstance(item, str) and item.strip():
                out.append(item.strip())
    elif isinstance(kw_field, str):
        out = [x.strip() for x in re.split(r"[,;]", kw_field) if x.strip()]
    return out

def load_employees():
    with open(DATA_DIR / "radon_employees_inp.json") as f:
        inp_emps = json.load(f)
    with open(DATA_DIR / "radon_employees_uam.json") as f:
        uam_emps = json.load(f)

    INP_UUID = "e4059d4a-c713-487c-aeb1-a2f4e0ff4e87"
    UAM_UUID = "9eec5244-9085-4de9-9ad9-a77b7ad693bc"

    emp_info = {}
    name_to_emp = defaultdict(list)

    def process(emps, target_uuid, inst_label):
        active_cnt = 0
        disc_counts = Counter()
        for e in emps:
            pd_d = e.get("personalData") or {}
            fn = (pd_d.get("firstName") or "").strip()
            ln = (pd_d.get("lastName") or "").strip()
            active = False
            discs = set()
            for em in e.get("employments") or []:
                if em.get("employingInstitutionUuid") == target_uuid:
                    if not em.get("endDate"):
                        active = True
                    dd = em.get("declaredDisciplines") or {}
                    if dd.get("firstDisciplineName"):
                        discs.add(dd["firstDisciplineName"])
                    if dd.get("secondDisciplineName"):
                        discs.add(dd["secondDisciplineName"])
            if active:
                active_cnt += 1
                for d in discs:
                    disc_counts[d] += 1
            key = f"{inst_label}:{e.get('id')}"
            rec = {
                "key": key,
                "inst": inst_label,
                "name": f"{fn} {ln}".strip(),
                "norm_name": norm_title(f"{fn} {ln}"),
                "norm_rev": norm_title(f"{ln} {fn}"),
                "last_norm": norm_title(ln),
                "active": active,
                "disciplines": sorted(discs),
            }
            emp_info[key] = rec
            name_to_emp[(inst_label, rec["norm_name"])].append(key)
            name_to_emp[(inst_label, rec["norm_rev"])].append(key)
        return active_cnt, disc_counts

    inp_active, inp_discs = process(inp_emps, INP_UUID, "INP PAN")
    uam_active, uam_discs = process(uam_emps, UAM_UUID, "UAM")
    return emp_info, name_to_emp, {
        "inp_active": inp_active, "inp_total": len(inp_emps),
        "uam_active": uam_active, "uam_total": len(uam_emps),
        "uam_discs": dict(uam_discs), "inp_discs": dict(inp_discs),
    }

def build_unified_corpus(emp_info, name_to_emp):
    with open(DATA_DIR / "radon_publications_2021_2026.json") as f:
        radon_pubs = json.load(f)

    corpus = {}
    doi_index = {}
    title_year_index = {}

    def get_or_create(doi, title, year):
        nd = norm_doi(doi)
        nt = norm_title(title)
        yr = int(year) if year and str(year).isdigit() else 0
        if nd and nd in doi_index:
            return doi_index[nd]
        if nt and (nt, yr) in title_year_index:
            return title_year_index[(nt, yr)]
        if nt and len(nt) > 25:
            for dy in (-1, 1):
                if (nt, yr + dy) in title_year_index:
                    return title_year_index[(nt, yr + dy)]
        key = f"doi:{nd}" if nd else f"ty:{nt}_{yr}"
        rec = {
            "id": key,
            "doi": nd,
            "title": norm_text(title),
            "other_titles": [],
            "year": yr,
            "type": "",
            "language": "",
            "abstracts": [],
            "keywords": [],
            "topics": [],
            "venue": "",
            "book_title": "",
            "sources": set(),
            "institutions": set(),
            "uam_units": set(),
            "employee_keys": set(),
            "disciplines": set(),
            "asjc": "",
            "policy_citations": 0,
            "citations": 0,
        }
        corpus[key] = rec
        if nd:
            doi_index[nd] = key
        if nt:
            title_year_index[(nt, yr)] = key
        return key

    # 1. RAD-on publications
    for p in radon_pubs:
        yr = p.get("year")
        if not yr or not (2021 <= int(yr) <= 2026):
            continue
        k = get_or_create(p.get("doi"), p.get("title"), yr)
        r = corpus[k]
        r["sources"].add("POL-on/RAD-on")
        if not r["type"]:
            r["type"] = norm_text(p.get("type"))
        if not r["language"]:
            r["language"] = norm_text(p.get("mainLanguage"))
        if not r["venue"]:
            r["venue"] = norm_text(p.get("journal") or p.get("book") or "")
        if p.get("book"):
            r["book_title"] = norm_text(p.get("book"))
        for ot in p.get("otherTitles") or []:
            v = norm_text(ot.get("title") or ot.get("value") or "") if isinstance(ot, dict) else norm_text(ot)
            if v and v not in r["other_titles"]:
                r["other_titles"].append(v)
        abs_txt = extract_radon_abstracts(p.get("abstracts"))
        if abs_txt:
            r["abstracts"].append(abs_txt)
        r["keywords"].extend(extract_radon_keywords(p.get("keywords")))
        for inst in p.get("institutions") or []:
            r["institutions"].add(inst)
        for u in p.get("uam_units") or []:
            r["uam_units"].add(u)
        for ek in p.get("matched_employee_ids") or []:
            r["employee_keys"].add(ek)
        for d in p.get("matched_disciplines") or []:
            r["disciplines"].add(d)

    # 2. OpenAlex INP PAN
    with open(DATA_DIR / "openalex_inp_2021_2026.json") as f:
        oa_inp = json.load(f)
    for w in oa_inp:
        yr = w.get("year")
        if not yr or not (2021 <= int(yr) <= 2026):
            continue
        k = get_or_create(w.get("doi"), w.get("title"), yr)
        r = corpus[k]
        r["sources"].add("OpenAlex")
        r["institutions"].add("INP PAN")
        if w.get("abstract"):
            r["abstracts"].append(w["abstract"])
        r["keywords"].extend(w.get("keywords") or [])
        r["topics"].extend(w.get("topics") or [])
        if w.get("primary_topic"):
            r["topics"].append(w["primary_topic"])
        if not r["venue"] and w.get("source"):
            r["venue"] = w["source"]
        if not r["type"] and w.get("type"):
            r["type"] = w["type"]
        if not r["language"] and w.get("language"):
            r["language"] = w["language"]
        for aname in w.get("inp_authors") or []:
            na = norm_title(aname)
            for ek in name_to_emp.get(("INP PAN", na), []):
                r["employee_keys"].add(ek)
        if not any(d.startswith("INP PAN:") for d in r["disciplines"]):
            r["disciplines"].add("INP PAN:nauki prawne")

    # 3. UAM Scopus (strictly filtered to our 487 researchers OR strict Social Sciences/Law ASJC)
    uam_emp_by_last = defaultdict(list)
    for ek, info in emp_info.items():
        if info["inst"] == "UAM":
            uam_emp_by_last[info["last_norm"]].append(info)

    with open(DATA_DIR / "uam_scopus_2021_2026.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            yr = int(float(row["Year"])) if row.get("Year") else 0
            if not (2021 <= yr <= 2026):
                continue
            nd = norm_doi(row.get("DOI"))
            nt = norm_title(row.get("Title"))
            existed = (nd in doi_index) or ((nt, yr) in title_year_index)

            asjc_raw = norm_text(row.get("All Science Journal Classification (ASJC) field name"))
            asjc_parts = [x.strip().lower() for x in asjc_raw.split("|") if x.strip()]
            in_strict_asjc = any(a in STRICT_SCOPUS_ASJC for a in asjc_parts)

            matched_uam_eks = set()
            for a_part in re.split(r"[|;]", norm_text(row.get("Authors"))):
                a_part = a_part.strip()
                if not a_part:
                    continue
                pieces = [x.strip() for x in a_part.split(",")]
                ln_norm = norm_title(pieces[0]) if pieces else ""
                fn_init = norm_title(pieces[1])[:1] if len(pieces) > 1 and norm_title(pieces[1]) else ""
                if ln_norm in uam_emp_by_last:
                    for info in uam_emp_by_last[ln_norm]:
                        emp_fn_init = norm_title(info["name"].split()[0])[:1] if info["name"] else ""
                        if not fn_init or not emp_fn_init or fn_init == emp_fn_init:
                            matched_uam_eks.add(info["key"])

            if not existed and not matched_uam_eks and not in_strict_asjc:
                continue

            # Drop clearly STEM-only records even if author shares a surname
            stem_only = asjc_parts and all(
                any(st in a for st in ["chemistry", "physics", "biology", "biochem", "materials", "astronomy", "geology", "earth", "veterinary", "plant", "ecology", "medicine", "neuroscience", "mathematics", "engineering"])
                for a in asjc_parts
            )
            if stem_only and not existed:
                continue

            k = get_or_create(row.get("DOI"), row.get("Title"), yr)
            r = corpus[k]
            r["sources"].add("Scopus")
            r["institutions"].add("UAM")
            if row.get("Abstract"):
                r["abstracts"].append(norm_text(row["Abstract"]))
            # Store Scopus Topic Cluster / Topic for reference only (not used for keyword matching to avoid broad-cluster spillover)
            if row.get("Topic name") and norm_text(row.get("Topic name")) != "-":
                r["topics"].append(norm_text(row["Topic name"]))
            if asjc_raw:
                r["asjc"] = asjc_raw
            if row.get("Policy citations"):
                try:
                    r["policy_citations"] = max(r["policy_citations"], int(float(row["Policy citations"])))
                except Exception:
                    pass
            if row.get("Citations"):
                try:
                    r["citations"] = max(r["citations"], int(float(row["Citations"])))
                except Exception:
                    pass
            for ek in matched_uam_eks:
                r["employee_keys"].add(ek)
                for d in emp_info[ek]["disciplines"]:
                    r["disciplines"].add(f"UAM:{d}")
            if not r["venue"] and row.get("Scopus Source title"):
                r["venue"] = norm_text(row["Scopus Source title"])
            if not r["language"] and row.get("Language"):
                r["language"] = norm_text(row["Language"]).lower()[:3]
            if not r["disciplines"] and asjc_parts:
                if "law" in asjc_parts:
                    r["disciplines"].add("UAM:nauki prawne")
                else:
                    r["disciplines"].add("UAM:nauki społeczne")

    # 4. Enrich existing records with UAM OpenAlex abstracts (no new records added, only enrichment)
    with open(DATA_DIR / "uam_openalex_2021_2026.csv", newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            yr = int(float(row["publication_year"])) if row.get("publication_year") else 0
            nd = norm_doi(row.get("doi"))
            nt = norm_title(row.get("display_name"))
            k = None
            if nd and nd in doi_index:
                k = doi_index[nd]
            elif nt and (nt, yr) in title_year_index:
                k = title_year_index[(nt, yr)]
            if k:
                r = corpus[k]
                r["sources"].add("OpenAlex")
                if row.get("abstract"):
                    r["abstracts"].append(norm_text(row["abstract"]))
                pt = norm_text(row.get("primary_topic.display_name"))
                if pt:
                    r["topics"].append(pt)
    return corpus

def classify_record(r):
    title_block = " | ".join([r["title"]] + r["other_titles"] + ([r["book_title"]] if r.get("book_title") else []))
    if HISTORICAL_OR_BIO_NOISE.search(title_block):
        return {}
    # Match strictly on Title, Other Titles, Book Title (for chapters/commentaries), explicit Keywords, and Abstracts
    meta_block = " | ".join(r["keywords"])
    abs_block = " | ".join(r["abstracts"])
    full_text = f"{title_block} | {meta_block} | {abs_block}"
    hits = {}
    for code, name, spd, annex, patterns in COMPILED_AREAS:
        matched_lbls = []
        for pat, lbl in patterns:
            if pat.search(full_text):
                matched_lbls.append(lbl)
        if matched_lbls:
            hits[code] = matched_lbls
    return hits

def analyze_projects():
    with open(DATA_DIR / "radon_projects_inp.json") as f:
        inp_p = json.load(f)
    with open(DATA_DIR / "radon_projects_uam.json") as f:
        uam_p = json.load(f)

    project_exclude, _ = load_overrides()

    def filter_recent(ps, inst):
        kept = []
        for p in ps:
            if f"project:{p.get('projectUuid')}" in project_exclude:
                continue
            sd = str(p.get("projectStartDate") or "")
            ed = str(p.get("projectEndDate") or "")
            ey = int(ed[:4]) if len(ed) >= 4 and ed[:4].isdigit() else 9999
            sy = int(sd[:4]) if len(sd) >= 4 and sd[:4].isdigit() else 0
            if ey >= 2021 and sy <= 2026:
                title = norm_text(p.get("projectTitleEn") or p.get("projectTitlePl"))
                if HISTORICAL_OR_BIO_NOISE.search(title):
                    continue
                txt = " | ".join([
                    norm_text(p.get("projectTitlePl")),
                    norm_text(p.get("projectTitleEn")),
                    norm_text(p.get("keywords")),
                    norm_text(p.get("projectAbstractPl")),
                    norm_text(p.get("projectAbstractEn")),
                ])
                hits = {}
                for code, _, _, _, patterns in COMPILED_AREAS:
                    lbls = [lbl for pat, lbl in patterns if pat.search(txt)]
                    if lbls:
                        hits[code] = lbls
                kept.append({
                    "uuid": p.get("projectUuid"),
                    "inst": inst,
                    "title": title,
                    "start": sd[:10],
                    "end": ed[:10],
                    "hits": hits,
                })
        return kept

    inp_recent = filter_recent(inp_p, "INP PAN")
    uam_recent = filter_recent(uam_p, "UAM")
    proj_by_area = defaultdict(lambda: {"total": 0, "UAM": 0, "INP PAN": 0, "titles": []})
    matched_proj_uuids = set()
    for pr in inp_recent + uam_recent:
        if pr["hits"]:
            matched_proj_uuids.add(pr["uuid"])
            for code in pr["hits"]:
                proj_by_area[code]["total"] += 1
                proj_by_area[code][pr["inst"]] += 1
                if len(proj_by_area[code]["titles"]) < 5:
                    proj_by_area[code]["titles"].append(f"[{pr['inst']}] {pr['title'][:100]}")
    return proj_by_area, len(inp_recent), len(uam_recent), len(matched_proj_uuids)


def load_overrides():
    path = ROOT / "config" / "review_overrides.csv"
    exclude, set_areas = set(), {}
    if path.exists():
        with open(path, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if row["action"] == "exclude":
                    exclude.add(row["key"])
                elif row["action"] == "set_areas":
                    set_areas[row["key"]] = [a for a in row["areas"].split(";") if a]
    return exclude, set_areas


def pub_id(key, sources):
    """Public identifier: the internal key, or a hash for works known only from Scopus (their titles are not redistributed)."""
    if set(sources) & {"POL-on/RAD-on", "OpenAlex"}:
        return key
    return "scopus:" + hashlib.sha1(key.encode("utf-8")).hexdigest()[:12]


SOC_DISCIPLINES = ["socjolog", "pedagogik", "polityc", "kultur", "społeczne"]


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    emp_info, name_to_emp, emp_stats = load_employees()
    corpus = build_unified_corpus(emp_info, name_to_emp)
    exclude, set_areas = load_overrides()
    names = {code: name for code, name, _, _, _ in FRA_AREAS}

    areas = {code: {"code": code, "name": name, "spd": spd, "basis": annex, "pubs_total": 0, "pubs_uam": 0, "pubs_inp": 0,
                    "pubs_both": 0, "pubs_law": 0, "pubs_social": 0, "pubs_interdisc": 0, "researchers": set(),
                    "researchers_uam": set(), "researchers_inp": set(), "subtopics": Counter()}
             for code, name, spd, annex, _ in FRA_AREAS}
    kept, n_classified, n_unlinked, n_excluded = [], 0, 0, 0
    researchers, disc_researchers, disc_pubs = set(), defaultdict(set), Counter()
    sources, years = Counter(), Counter()

    for key, r in corpus.items():
        hits = classify_record(r)
        if not hits:
            continue
        n_classified += 1
        if not r["employee_keys"]:          # variant B: keep only works linked to a researcher of UAM or INP PAN
            n_unlinked += 1
            continue
        pid = pub_id(key, r["sources"])
        if key in exclude or pid in exclude:  # manual review
            n_excluded += 1
            continue
        if key in set_areas or pid in set_areas:
            hits = {c: hits.get(c, []) for c in set_areas.get(key, set_areas.get(pid, []))}
        in_uam, in_inp = "UAM" in r["institutions"], "INP PAN" in r["institutions"]
        is_law = any("nauki prawne" in d for d in r["disciplines"]) or in_inp
        is_soc = any(any(sd in d for sd in SOC_DISCIPLINES) for d in r["disciplines"])
        for ek in r["employee_keys"]:
            researchers.add(ek)
            for d in emp_info.get(ek, {}).get("disciplines", []):
                disc_researchers[f"{emp_info[ek]['inst']}:{d}"].add(ek)
        for d in r["disciplines"]:
            disc_pubs[d] += 1
        sources.update(r["sources"]); years[r["year"]] += 1
        for code, lbls in hits.items():
            a = areas[code]
            a["pubs_total"] += 1
            a["pubs_uam"] += in_uam; a["pubs_inp"] += in_inp; a["pubs_both"] += in_uam and in_inp
            if is_law and is_soc: a["pubs_interdisc"] += 1
            elif is_law: a["pubs_law"] += 1
            elif is_soc: a["pubs_social"] += 1
            for ek in r["employee_keys"]:
                a["researchers"].add(ek)
                (a["researchers_uam"] if ek.startswith("UAM:") else a["researchers_inp"]).add(ek)
            a["subtopics"].update(lbls)
        open_title = bool(r["sources"] & {"POL-on/RAD-on", "OpenAlex"})  # Scopus-only metadata is not redistributed
        kept.append({"key": pid, "doi": r["doi"], "year": r["year"], "title": r["title"] if open_title else "",
                     "institutions": ";".join(sorted(r["institutions"])), "sources": ";".join(sorted(r["sources"])),
                     "areas": ";".join(names[c] for c in hits), "subtopics": ";".join(sorted({l for v in hits.values() for l in v}))})

    proj_by_area, n_proj_inp, n_proj_uam, n_proj_fr = analyze_projects()
    total_uam = sum("UAM" in k["institutions"].split(";") for k in kept)
    total_inp = sum("INP PAN" in k["institutions"].split(";") for k in kept)
    total_both = sum(k["institutions"] == "INP PAN;UAM" for k in kept)
    disc = {d: {"researchers": len(s), "publications": disc_pubs[d]} for d, s in sorted(disc_researchers.items(), key=lambda x: -len(x[1]))}
    law_r = len({ek for d, s in disc_researchers.items() if "nauki prawne" in d for ek in s})
    out_areas = []
    for code, name, _, _, _ in FRA_AREAS:
        a = areas[code]; pr = proj_by_area[code]
        out_areas.append({k: v for k, v in a.items() if k not in ("researchers", "researchers_uam", "researchers_inp", "subtopics")} | {
            "researchers_total": len(a["researchers"]), "researchers_uam": len(a["researchers_uam"]),
            "researchers_inp": len(a["researchers_inp"]), "projects_total": pr["total"], "projects_uam": pr["UAM"],
            "projects_inp": pr["INP PAN"], "subtopics": dict(a["subtopics"].most_common())})
    meta = {"period": "2021-2026", "variant": "B (works linked to a UAM or INP PAN researcher; manual review applied)",
            "total_corpus_in_scope": len(corpus), "classified_any_area": n_classified,
            "dropped_not_linked_to_researcher": n_unlinked, "dropped_manual_review": n_excluded,
            "total_fr_pubs": len(kept), "total_fr_uam": total_uam, "total_fr_inp": total_inp, "total_fr_both": total_both,
            "unique_fr_researchers_total": len(researchers),
            "unique_fr_researchers_uam": sum(e.startswith("UAM:") for e in researchers),
            "unique_fr_researchers_inp": sum(e.startswith("INP PAN:") for e in researchers),
            "researchers_with_law_discipline": law_r, "researchers_other_disciplines": len(researchers) - law_r,
            "sources": dict(sources), "years": {str(k): v for k, v in sorted(years.items())},
            "staff_in_scope": {"inp_pan": emp_stats["inp_total"], "uam_five_disciplines": emp_stats["uam_total"],
                               "uam_by_discipline": {d: emp_stats["uam_discs"].get(d, 0) for d in
                                                     ["nauki prawne", "nauki o polityce i administracji", "pedagogika", "nauki socjologiczne", "nauki o kulturze i religii"]}},
            "projects_in_scope": {"inp": n_proj_inp, "uam": n_proj_uam, "fr_matched": n_proj_fr},
            "disciplines_fr": disc}
    with open(OUT_DIR / "summary.json", "w", encoding="utf-8") as f:
        json.dump({"meta": meta, "areas": out_areas}, f, ensure_ascii=False, indent=2)
    with open(OUT_DIR / "areas_summary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["area", "publications", "uam", "inp_pan", "joint", "law_only", "social_only", "interdisciplinary",
                    "researchers", "researchers_uam", "researchers_inp_pan", "projects", "main_subtopics"])
        for a in out_areas:
            w.writerow([a["name"], a["pubs_total"], a["pubs_uam"], a["pubs_inp"], a["pubs_both"], a["pubs_law"], a["pubs_social"],
                        a["pubs_interdisc"], a["researchers_total"], a["researchers_uam"], a["researchers_inp"], a["projects_total"],
                        "; ".join(f"{k} ({v})" for k, v in list(a["subtopics"].items())[:4])])
    with open(OUT_DIR / "publications.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(kept[0].keys())); w.writeheader()
        w.writerows(sorted(kept, key=lambda k: (k["year"], k["title"])))
    with open(OUT_DIR / "taxonomy.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f); w.writerow(["area_code", "area", "spd", "basis", "subtopic", "regex"])
        for code, name, spd, annex, pats in FRA_AREAS:
            for pat, lbl in pats:
                w.writerow([code, name, spd, annex, lbl, pat])
    print(json.dumps({k: meta[k] for k in ["total_corpus_in_scope", "classified_any_area", "dropped_not_linked_to_researcher",
                                           "dropped_manual_review", "total_fr_pubs", "total_fr_uam", "total_fr_inp", "total_fr_both",
                                           "unique_fr_researchers_total", "researchers_with_law_discipline", "projects_in_scope"]}, indent=1))


if __name__ == "__main__":
    main()
