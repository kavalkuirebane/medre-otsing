"""
MEDRE tegevuslubade otsing - Streamlit veebirakendus
=====================================================
Otsi Eesti Terviseameti registrist tervishoiuasutuste tegevuslubasid,
tegevuskohti ja osutatavaid teenuseid.

Käivitamine kohalikult:
    pip install streamlit
    streamlit run app.py

Avaldamine: vt README.md (Streamlit Cloud)
"""

import gzip
import io
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime

import streamlit as st

OPEN_DATA_URL = "https://medre.tehik.ee/api-common/public/companies/open-data"

st.set_page_config(
    page_title="MEDRE tegevuslubade otsing",
    page_icon="⚕",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# --- Kohandatud stiilid ---
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:wght@400;600;800&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', sans-serif;
}
h1, h2, h3 { font-family: 'Fraunces', serif; letter-spacing: -0.02em; }
h1 { font-weight: 800; }
code, pre, .mono { font-family: 'JetBrains Mono', monospace; }

.brand {
    display: flex; align-items: baseline; gap: 0.6rem;
    border-bottom: 2px solid #1a1a1a; padding-bottom: 0.8rem; margin-bottom: 1.2rem;
}
.brand-mark {
    font-family: 'Fraunces', serif; font-size: 2.4rem; font-weight: 800;
    line-height: 1; color: #1a1a1a;
}
.brand-sub {
    font-family: 'JetBrains Mono', monospace; font-size: 0.75rem;
    text-transform: uppercase; letter-spacing: 0.1em; color: #6b6b6b;
}

.license-card {
    border: 1px solid #e5e5e5; border-radius: 8px;
    padding: 1rem 1.2rem; margin-bottom: 0.8rem; background: #fafafa;
}
.license-num {
    font-family: 'JetBrains Mono', monospace; font-weight: 600;
    font-size: 1rem; color: #1a1a1a;
}
.license-type {
    display: inline-block; padding: 0.15rem 0.6rem;
    background: #1a1a1a; color: white; border-radius: 4px;
    font-size: 0.75rem; font-weight: 500; margin-left: 0.5rem;
    text-transform: uppercase; letter-spacing: 0.05em;
}
.license-dates {
    font-family: 'JetBrains Mono', monospace;
    font-size: 0.8rem; color: #6b6b6b; margin-left: 0.5rem;
}
.location {
    border-left: 3px solid #1a1a1a; padding-left: 0.8rem;
    margin: 0.6rem 0; font-size: 0.92rem;
}
.service {
    font-size: 0.85rem; color: #444; padding: 0.1rem 0;
}
.service-code {
    font-family: 'JetBrains Mono', monospace; font-size: 0.78rem;
    color: #888; margin-right: 0.4rem;
}
.stat-row {
    display: flex; gap: 2rem; margin: 0.8rem 0 1.5rem 0;
    padding: 0.8rem 1rem; background: #f5f5f5; border-radius: 6px;
}
.stat-item { display: flex; flex-direction: column; }
.stat-num {
    font-family: 'Fraunces', serif; font-size: 1.8rem; font-weight: 800;
    line-height: 1; color: #1a1a1a;
}
.stat-label {
    font-family: 'JetBrains Mono', monospace; font-size: 0.7rem;
    text-transform: uppercase; letter-spacing: 0.08em;
    color: #6b6b6b; margin-top: 0.2rem;
}
</style>
""", unsafe_allow_html=True)


# --- Andmete laadimine vahemäluga ---
@st.cache_data(ttl=24 * 60 * 60, show_spinner=False)
def lae_avaandmed() -> bytes:
    """Laeb XML-i alla, vahemällu 24h."""
    req = urllib.request.Request(OPEN_DATA_URL, headers={
        "Accept": "application/xml",
        "Accept-Encoding": "gzip",
        "User-Agent": "medre-streamlit/1.0",
    })
    with urllib.request.urlopen(req, timeout=300) as resp:
        data = resp.read()
        if resp.headers.get("Content-Encoding") == "gzip":
            data = gzip.decompress(data)
    return data


def teksti(elem) -> str:
    if elem is None or elem.text is None:
        return ""
    return elem.text.strip()


@st.cache_data(ttl=24 * 60 * 60, show_spinner=False)
def parsi_andmed(_xml_bytes: bytes) -> list[dict]:
    """Parsib XML-i Pythoni andmestruktuuriks. Cache põhineb baidi sisul."""
    asutused = []
    for _, elem in ET.iterparse(io.BytesIO(_xml_bytes), events=("end",)):
        if elem.tag != "asutus":
            continue
        asutus = {
            "registrikood": teksti(elem.find("registrikood")),
            "nimi": teksti(elem.find("nimi")),
            "aadress": teksti(elem.find("aadress")),
            "tegevusload": [],
        }
        for luba in elem.findall("./tegevusload/tegevusluba"):
            ld = {
                "tegevusloa_number": teksti(luba.find("tegevusloa_number")),
                "alates": teksti(luba.find("alates")),
                "kuni": teksti(luba.find("kuni")),
                "loaliik_nimi": teksti(luba.find("loaliik_nimi")),
                "haiglaliik_nimi": teksti(luba.find("haiglaliik_nimi")),
                "tegevuskohad": [],
            }
            for koht in luba.findall("./tegevuskohad/tegevuskoht"):
                ld["tegevuskohad"].append({
                    "aadress": teksti(koht.find("aadress")),
                    "teenused": [
                        {"kood": teksti(t.find("kood")),
                         "nimi": teksti(t.find("nimi"))}
                        for t in koht.findall("./teenused/teenus")
                    ],
                })
            asutus["tegevusload"].append(ld)
        asutused.append(asutus)
        elem.clear()
    return asutused


def otsi(asutused: list[dict], päring: str) -> list[dict]:
    päring = päring.strip()
    if not päring:
        return []
    on_regkood = päring.isdigit() and len(päring) == 8
    if on_regkood:
        return [a for a in asutused if a["registrikood"] == päring]
    p = päring.lower()
    return [a for a in asutused if p in a["nimi"].lower()]


# --- UI ---
st.markdown("""
<div class="brand">
  <span class="brand-mark">⚕ medre</span>
  <span class="brand-sub">Tegevuslubade otsing &middot; Avaandmed</span>
</div>
""", unsafe_allow_html=True)

st.markdown(
    "Otsi Eesti tervishoiuasutuste tegevuslubasid, tegevuskohti ja "
    "osutatavaid teenuseid. Andmed pärinevad otse Terviseameti "
    "[avaandmete API-st](https://medre.tehik.ee/api-common/public/companies/open-data) "
    "ja uuenevad iga 24 tunni järel."
)

# Andmete laadimine spinner-iga
with st.status("Laen avaandmeid Terviseamet'ist...", expanded=False) as status:
    try:
        xml_bytes = lae_avaandmed()
        st.write(f"✓ Allalaaditud: {len(xml_bytes):,} baiti")
        asutused = parsi_andmed(xml_bytes)
        st.write(f"✓ Parsitud: {len(asutused):,} tervishoiuasutust")
        status.update(label=f"Andmebaas valmis – {len(asutused):,} asutust", state="complete")
    except Exception as e:
        status.update(label=f"Laadimine ebaõnnestus: {e}", state="error")
        st.stop()

# Otsing
col1, col2 = st.columns([4, 1])
with col1:
    päring = st.text_input(
        "Otsisõna",
        placeholder="nt Confido, Meliva, Ida-Tallinna Keskhaigla, või registrikood (12381384)",
        label_visibility="collapsed",
    )
with col2:
    detailne = st.checkbox("Kõik teenused", value=False,
                           help="Näita iga tegevuskoha juures kõiki teenusekoode")

if not päring:
    st.info("👆 Trüki ülaltoodud kasti ettevõtte nimi (osaline kattumine sobib) "
            "või 8-kohaline registrikood.")
    st.stop()

tulemused = otsi(asutused, päring)

if not tulemused:
    st.warning(f"Ei leidnud ühtegi vastet otsisõnale **{päring}**. "
               "Proovi lühemat otsisõna või kontrolli registrikoodi.")
    st.stop()

# Statistika riba
kokku_load = sum(len(a["tegevusload"]) for a in tulemused)
kokku_kohad = sum(len(l["tegevuskohad"]) for a in tulemused for l in a["tegevusload"])
kokku_teenuseid = sum(len(k["teenused"]) for a in tulemused
                      for l in a["tegevusload"] for k in l["tegevuskohad"])

st.markdown(f"""
<div class="stat-row">
  <div class="stat-item">
    <div class="stat-num">{len(tulemused)}</div>
    <div class="stat-label">Asutust</div>
  </div>
  <div class="stat-item">
    <div class="stat-num">{kokku_load}</div>
    <div class="stat-label">Tegevusluba</div>
  </div>
  <div class="stat-item">
    <div class="stat-num">{kokku_kohad}</div>
    <div class="stat-label">Tegevuskohta</div>
  </div>
  <div class="stat-item">
    <div class="stat-num">{kokku_teenuseid}</div>
    <div class="stat-label">Teenuse kirjet</div>
  </div>
</div>
""", unsafe_allow_html=True)

for a in tulemused:
    st.markdown(f"### {a['nimi']}")
    st.markdown(
        f"<span class='mono' style='color:#6b6b6b'>"
        f"Registrikood {a['registrikood']} &middot; {a['aadress']}</span>",
        unsafe_allow_html=True,
    )

    for luba in a["tegevusload"]:
        kuni = luba["kuni"] or "tähtajatu"
        haigla = (f" &middot; {luba['haiglaliik_nimi']}"
                  if luba["haiglaliik_nimi"] else "")

        kaart = (
            f"<div class='license-card'>"
            f"<div>"
            f"<span class='license-num'>{luba['tegevusloa_number']}</span>"
            f"<span class='license-type'>{luba['loaliik_nimi']}</span>"
            f"<span class='license-dates'>{luba['alates']} – {kuni}{haigla}</span>"
            f"</div>"
        )
        for koht in luba["tegevuskohad"]:
            kaart += f"<div class='location'><strong>📍 {koht['aadress']}</strong>"
            if detailne:
                for t in koht["teenused"]:
                    kaart += (f"<div class='service'>"
                              f"<span class='service-code'>{t['kood']}</span>"
                              f"{t['nimi']}</div>")
            else:
                n = len(koht["teenused"])
                if n:
                    näited = ", ".join(t["nimi"] for t in koht["teenused"][:3])
                    rohkem = f" <em>(+{n - 3} veel)</em>" if n > 3 else ""
                    kaart += (f"<div class='service'>"
                              f"<strong>{n} teenust:</strong> {näited}{rohkem}</div>")
            kaart += "</div>"
        kaart += "</div>"
        st.markdown(kaart, unsafe_allow_html=True)

    # CSV allalaadimise nupp
    import csv as csv_mod
    import io as io_mod
    buf = io_mod.StringIO()
    w = csv_mod.writer(buf, delimiter=";")
    w.writerow(["registrikood", "asutuse_nimi", "tegevusloa_number", "loaliik",
                "alates", "kuni", "tegevuskoha_aadress",
                "teenuse_kood", "teenuse_nimi"])
    for luba in a["tegevusload"]:
        for koht in luba["tegevuskohad"]:
            for t in (koht["teenused"] or [{"kood": "", "nimi": ""}]):
                w.writerow([a["registrikood"], a["nimi"],
                            luba["tegevusloa_number"], luba["loaliik_nimi"],
                            luba["alates"], luba["kuni"],
                            koht["aadress"], t["kood"], t["nimi"]])
    st.download_button(
        f"⬇ Lae alla {a['nimi']} CSV",
        data="\ufeff" + buf.getvalue(),
        file_name=f"{a['registrikood']}_{a['nimi'].replace(' ', '_')}.csv",
        mime="text/csv",
        key=f"dl_{a['registrikood']}",
    )
    st.divider()

st.caption(
    f"Andmed: Terviseamet (TEHIK) avaandmed &middot; "
    f"Vahemälu uuendatud {datetime.now().strftime('%Y-%m-%d %H:%M')} &middot; "
    f"Andmestik uuendatakse automaatselt iga 24h"
)
