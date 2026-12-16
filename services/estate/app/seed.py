"""Deterministic synthetic seed data for the simulated estate.

All random draws come from `random.Random(SEED)`; only "today" (the real current
date, or `ESTATE_TODAY`) varies between runs, so relative dates stay business-realistic.
"""

from __future__ import annotations

import datetime as dt
import random
import unicodedata
from typing import Any

from .store import SITES, Store, add_business_days, at_time

SEED = 20261216

KEY_PARTIES = ("C-10021", "C-10045", "C-10078", "C-10112", "C-10150", "C-20003", "C-30007")

# --------------------------------------------------------------------------- catalogue

Product = tuple  # (sku, description, brand, category, matkl, unit, pack, price, weight, status, successor)


def _fr(value: str) -> str:
    return value.replace(".", ",")


def _catalogue() -> list[Product]:
    items: list[Product] = []

    def add(sku, desc, brand, cat, matkl, unit, pack, price, weight, status="active", successor=None):
        items.append((sku, desc, brand, cat, matkl, unit, pack, round(price, 2), weight, status, successor))

    prot = ("Protection modulaire", "PROT")
    vlt_1p = {2: 11.60, 6: 9.40, 10: 9.40, 16: 9.80, 20: 10.20, 25: 11.40, 32: 12.90}
    for r, p in vlt_1p.items():
        add(f"VLT-DJ{r}-1P", f"Disjoncteur modulaire 1P+N {r}A courbe C 6kA", "Voltis", *prot, "PCE", 12, p, 0.12)
    for r, p in vlt_1p.items():
        price = 10.15 if r == 16 else p * 1.036
        add(f"AMP-DJ{r}-1P", f"Disjoncteur 1P+N {r}A courbe C 6kA (Ampera)", "Ampera", *prot, "PCE", 12, price, 0.12)
    for r in (10, 16, 20):
        add(f"VLT-DJ{r}-1PD", f"Disjoncteur modulaire 1P+N {r}A courbe D 6kA", "Voltis", *prot, "PCE", 12, vlt_1p[r] * 1.45, 0.12)
    for r, p in {16: 52.40, 20: 54.90, 32: 61.80, 40: 74.50, 63: 118.00}.items():
        add(f"VLT-DJ{r}-3P", f"Disjoncteur modulaire 3P {r}A courbe C 10kA", "Voltis", *prot, "PCE", 1, p, 0.38)
    for r, p in {16: 55.20, 32: 64.90}.items():
        add(f"AMP-DJ{r}-3P", f"Disjoncteur 3P {r}A courbe C 10kA (Ampera)", "Ampera", *prot, "PCE", 1, p, 0.38)
    for r, p in {20: 89.00, 40: 112.00}.items():
        add(f"VLT-DJ{r}-4P", f"Disjoncteur modulaire 4P {r}A courbe C 10kA", "Voltis", *prot, "PCE", 1, p, 0.5)
    for r, p in {25: 42.90, 40: 46.50, 63: 58.70}.items():
        add(f"VLT-ID{r}-30", f"Interrupteur différentiel 2P {r}A 30mA type AC", "Voltis", *prot, "PCE", 6, p, 0.22)
    for r, p in {25: 54.30, 40: 59.80, 63: 72.40}.items():
        add(f"VLT-ID{r}-30A", f"Interrupteur différentiel 2P {r}A 30mA type A", "Voltis", *prot, "PCE", 6, p, 0.22)
    for r, p in {40: 78.60, 63: 92.40}.items():
        add(f"VLT-ID{r}-30F", f"Interrupteur différentiel 2P {r}A 30mA type F", "Voltis", *prot, "PCE", 6, p, 0.22)
    add("VLT-ID40-4P-30", "Interrupteur différentiel 4P 40A 30mA type AC", "Voltis", *prot, "PCE", 1, 132.00, 0.42)
    add("VLT-ID63-4P-30", "Interrupteur différentiel 4P 63A 30mA type AC", "Voltis", *prot, "PCE", 1, 156.00, 0.42)
    add("VLT-ID63-300", "Interrupteur différentiel 2P 63A 300mA type AC", "Voltis", *prot, "PCE", 6, 61.20, 0.22)
    add("AMP-ID40-30", "Interrupteur différentiel 2P 40A 30mA type AC (Ampera)", "Ampera", *prot, "PCE", 6, 48.10, 0.22)
    add("AMP-ID63-30", "Interrupteur différentiel 2P 63A 30mA type AC (Ampera)", "Ampera", *prot, "PCE", 6, 60.90, 0.22)
    add("AMP-ID40-30A", "Interrupteur différentiel 2P 40A 30mA type A (Ampera)", "Ampera", *prot, "PCE", 6, 61.70, 0.22)
    add("VLT-PF-T2-20KA", "Parafoudre modulaire type 2 1P+N 20kA", "Voltis", *prot, "PCE", 1, 89.00, 0.25, "discontinued", "VLT-PF-T2-40KA")
    add("VLT-PF-T2-40KA", "Parafoudre modulaire type 2 1P+N 40kA", "Voltis", *prot, "PCE", 1, 96.50, 0.25)
    add("VLT-PF-T2-3PN", "Parafoudre modulaire type 2 3P+N 40kA", "Voltis", *prot, "PCE", 1, 229.00, 0.45)
    add("VLT-CT25-2NO", "Contacteur modulaire 25A 2NO 230V", "Voltis", *prot, "PCE", 1, 31.40, 0.15)
    add("VLT-CT40-4NO", "Contacteur modulaire 40A 4NO 230V", "Voltis", *prot, "PCE", 1, 68.90, 0.3)
    add("VLT-CT25-HC", "Contacteur heures creuses 25A 2NO", "Voltis", *prot, "PCE", 1, 34.80, 0.15)
    add("VLT-TL16-1NO", "Télérupteur modulaire 16A 1NO 230V", "Voltis", *prot, "PCE", 1, 27.60, 0.1)
    add("VLT-MN-16A", "Minuterie modulaire 16A 1 à 7 min", "Voltis", *prot, "PCE", 1, 39.90, 0.1)
    add("VLT-IH-DIG", "Interrupteur horaire digital hebdomadaire", "Voltis", *prot, "PCE", 1, 64.50, 0.12)
    add("VLT-DL-2V", "Délesteur modulaire 2 voies", "Voltis", *prot, "PCE", 1, 145.00, 0.2)
    add("VLT-IS40-2P", "Interrupteur-sectionneur modulaire 2P 40A", "Voltis", *prot, "PCE", 1, 18.90, 0.15)
    add("VLT-IS63-4P", "Interrupteur-sectionneur modulaire 4P 63A", "Voltis", *prot, "PCE", 1, 39.80, 0.3)
    add("VLT-ARU-COF", "Bouton d'arrêt d'urgence en coffret", "Voltis", *prot, "PCE", 1, 41.00, 0.3)

    cab = ("Câbles", "CABL")
    for sec, length, p in [
        ("3G1.5", 100, 82.00), ("3G2.5", 100, 128.00), ("3G6", 50, 168.00), ("3G10", 50, 276.00),
        ("5G1.5", 100, 129.00), ("5G2.5", 100, 198.00), ("5G6", 50, 265.00), ("5G10", 50, 412.00),
        ("4G16", 50, 598.00),
    ]:
        add(f"KBL-RO2V-{sec}-{length}", f"Câble R2V {_fr(sec)} mm² couronne {length} m", "Kabelor", *cab, "ROL", 1, p, round(length * 0.18, 1))
    colors = {"BL": "bleu", "RG": "rouge", "VJ": "vert/jaune", "NR": "noir", "MR": "marron"}
    for sec, p in (("1.5", 21.90), ("2.5", 34.50)):
        for code, label in colors.items():
            add(f"KBL-H07VU-{sec}-{code}-100", f"Fil H07V-U {_fr(sec)} mm² {label} couronne 100 m", "Kabelor", *cab, "ROL", 1, p, 2.4)
    for sec, p in (("6", 89.00), ("10", 142.00), ("16", 219.00)):
        add(f"KBL-H07VR-{sec}-VJ-100", f"Fil H07V-R {sec} mm² vert/jaune couronne 100 m", "Kabelor", *cab, "ROL", 1, p, 7.5)
    add("KBL-H07RNF-3G2.5-50", "Câble souple H07RN-F 3G2,5 mm² couronne 50 m", "Kabelor", *cab, "ROL", 1, 148.00, 9.5)
    add("KBL-H07RNF-5G2.5-50", "Câble souple H07RN-F 5G2,5 mm² couronne 50 m", "Kabelor", *cab, "ROL", 1, 232.00, 14.0)

    led = ("Éclairage LED", "ECLA")
    add("LMX-PL600-40W", "Dalle LED 600×600 40W 4000K", "Lumexa", *led, "PCE", 4, 54.00, 3.1, "discontinued", "LMX-PL600-36W-G2")
    add("LMX-PL600-36W-G2", "Dalle LED 600×600 36W 4000K UGR<19 G2", "Lumexa", *led, "PCE", 4, 52.00, 3.0)
    add("LMX-PL600-30W-3000", "Dalle LED 600×600 30W 3000K", "Lumexa", *led, "PCE", 4, 49.50, 3.0)
    add("LMX-PL600-36W-DALI", "Dalle LED 600×600 36W 4000K DALI", "Lumexa", *led, "PCE", 4, 74.00, 3.2)
    add("LMX-PL1200-40W", "Dalle LED 1200×300 40W 4000K", "Lumexa", *led, "PCE", 4, 61.00, 3.3)
    for w, p in ((6, 12.90), (8, 14.20)):
        for k in (2700, 3000, 4000):
            add(f"LMX-SP{w}W-{k}", f"Spot LED encastré orientable {w}W {k}K IP20", "Lumexa", *led, "PCE", 10, p, 0.15)
    add("LMX-SP5W-2700", "Spot LED encastré orientable 5W 2700K IP20", "Lumexa", *led, "PCE", 10, 11.40, 0.15, "discontinued", "LMX-SP6W-2700")
    for w, d, p in ((12, 150, 19.90), (18, 200, 24.50), (24, 225, 31.00)):
        for k in (3000, 4000):
            add(f"LMX-DL{w}W-{k}", f"Downlight LED {w}W {k}K Ø{d} mm", "Lumexa", *led, "PCE", 6, p, 0.5)
    for length, w, p in ((600, 18, 22.50), (1200, 36, 29.90), (1500, 48, 36.80)):
        add(f"LMX-RE{length}-{w}W", f"Réglette étanche LED IP65 {length} mm {w}W 4000K", "Lumexa", *led, "PCE", 4, p, 1.2)
    for w, p in ((20, 24.00), (30, 31.50), (50, 46.00), (100, 89.00), (150, 149.00)):
        add(f"LMX-PR{w}W", f"Projecteur LED {w}W 4000K IP65 noir", "Lumexa", *led, "PCE", 1, p, 0.6 + w / 100)
    add("LMX-PR30W-DET", "Projecteur LED 30W 4000K IP65 avec détecteur", "Lumexa", *led, "PCE", 1, 39.00, 1.0)
    add("LMX-HB12W", "Hublot LED 12W IP65 blanc", "Lumexa", *led, "PCE", 6, 21.80, 0.6)
    add("LMX-HB12W-DET", "Hublot LED 12W IP65 avec détecteur", "Lumexa", *led, "PCE", 6, 28.50, 0.65)
    add("LMX-HB18W-DET", "Hublot LED 18W IP65 avec détecteur", "Lumexa", *led, "PCE", 6, 34.90, 0.8)
    for length, w, p in ((600, 9, 5.90), (1200, 18, 7.90), (1500, 24, 10.40)):
        add(f"LMX-T8-{length}-{w}W", f"Tube LED T8 {length} mm {w}W 4000K", "Lumexa", *led, "PCE", 25, p, 0.2)
    add("LMX-BAES-45LM", "Bloc autonome d'évacuation BAES 45 lm LED", "Lumexa", *led, "PCE", 1, 38.00, 0.5)
    add("LMX-BAEH-8LM", "Bloc autonome habitation BAEH 8 lm", "Lumexa", *led, "PCE", 1, 24.90, 0.4)
    add("LMX-RB-24V-5M-4000", "Ruban LED 24V 14,4W/m 4000K 5 m IP20", "Lumexa", *led, "PCE", 1, 29.00, 0.2)
    add("LMX-AL-24V-100W", "Alimentation LED 24V 100W IP67", "Lumexa", *led, "PCE", 1, 39.00, 0.6)
    add("LMX-APL-EXT-10W", "Applique extérieure LED 10W anthracite", "Lumexa", *led, "PCE", 1, 32.00, 0.7)
    add("LMX-BORNE-EXT-9W", "Borne d'éclairage extérieur LED 9W", "Lumexa", *led, "PCE", 1, 89.00, 2.5)
    add("LMX-SUSP-LIN-40W", "Suspension linéaire LED 40W 4000K 1500 mm", "Lumexa", *led, "PCE", 1, 129.00, 2.8)

    app = ("Appareillage", "APPA")
    functions = [
        ("PC", "Prise de courant 2P+T à griffes", 4.90), ("PC2", "Double prise de courant 2P+T précâblée", 12.40),
        ("VV", "Interrupteur va-et-vient 10A", 4.60), ("DVV", "Double va-et-vient 10A", 8.90),
        ("BP", "Bouton poussoir 10A", 5.20), ("VR", "Commande de volet roulant", 14.80),
        ("RJ", "Prise RJ45 cat6 STP", 11.90), ("TV", "Prise TV simple", 7.40),
        ("VAR", "Variateur rotatif LED 300W", 32.00), ("PL1", "Plaque de finition simple", 2.10),
        ("PL2", "Plaque de finition double horizontale", 3.90), ("PL3", "Plaque de finition triple horizontale", 5.80),
        ("SC", "Sortie de câble 20A", 6.20), ("USB", "Prise chargeur USB A+C", 29.00),
    ]
    for code, desc, p in functions:
        add(f"AMP-CEL-{code}-BL", f"{desc} - Célia blanc", "Ampera", *app, "PCE", 10, p, 0.08)
    for code, desc, p in functions:
        add(f"AMP-CEL-{code}-AN", f"{desc} - Célia anthracite", "Ampera", *app, "PCE", 10, p * 1.12, 0.08)
    for code, desc, p in functions[:10]:
        add(f"VLT-ARN-{code}-BL", f"{desc} - Arena blanc", "Voltis", *app, "PCE", 10, p * 0.95, 0.08)

    gai = ("Gaines et conduits", "GAIN")
    for d, length, p in ((16, 100, 31.50), (20, 100, 38.90), (25, 100, 52.80), (32, 50, 41.60)):
        add(f"KBL-ICTA-{d}-{length}", f"Gaine ICTA {d} mm couronne {length} m", "Kabelor", *gai, "ROL", 1, p, 3.0)
    add("KBL-ICTA-20-TF-100", "Gaine ICTA 20 mm avec tire-fil couronne 100 m", "Kabelor", *gai, "ROL", 1, 44.20, 3.2)
    add("KBL-ICTA-20-3G1.5-100", "Gaine ICTA 20 mm préfilée 3G1,5 mm² couronne 100 m", "Kabelor", *gai, "ROL", 1, 98.00, 6.5)
    add("KBL-ICTA-20-3G2.5-100", "Gaine ICTA 20 mm préfilée 3G2,5 mm² couronne 100 m", "Kabelor", *gai, "ROL", 1, 139.00, 9.0)
    for d, p in ((40, 39.00), (63, 59.00), (90, 89.00)):
        add(f"KBL-TPC-{d}-50", f"Gaine TPC rouge Ø{d} mm couronne 50 m", "Kabelor", *gai, "ROL", 1, p, 6.0)
    for d, p in ((16, 1.35), (20, 1.75), (25, 2.40)):
        add(f"KBL-IRL-{d}-3M", f"Tube IRL Ø{d} mm gris longueur 3 m", "Kabelor", *gai, "PCE", 30, p, 0.3)
    for size, p in (("20x12", 2.90), ("32x12.5", 3.90), ("40x16", 5.20)):
        add(f"KBL-MLR-{size}-2M", f"Moulure PVC {_fr(size).replace('x', '×')} mm blanche 2 m", "Kabelor", *gai, "PCE", 20, p, 0.3)
    add("KBL-GLT-60x110-2M", "Goulotte PVC 60×110 mm blanche 2 m avec couvercle", "Kabelor", *gai, "PCE", 4, 24.50, 2.0)
    add("KBL-GLT-80x60-2M", "Goulotte PVC 80×60 mm blanche 2 m avec couvercle", "Kabelor", *gai, "PCE", 4, 21.00, 1.6)
    add("KBL-BOX-ENC-1P", "Boîte d'encastrement Ø67 mm profondeur 40 mm", "Kabelor", *gai, "PCE", 100, 0.58, 0.03)
    add("KBL-BOX-ENC-2P", "Boîte d'encastrement double entraxe 71 mm", "Kabelor", *gai, "PCE", 50, 1.65, 0.06)
    add("KBL-BOX-DER-100", "Boîte de dérivation étanche 100×100 mm IP55", "Kabelor", *gai, "PCE", 20, 3.40, 0.15)
    add("KBL-BOX-PLAQ", "Boîte pour cloison sèche Ø67 mm", "Kabelor", *gai, "PCE", 100, 0.72, 0.03)
    add("KBL-COL-200x4.8", "Collier de serrage 200×4,8 mm noir (sachet de 100)", "Kabelor", *gai, "PCE", 1, 4.20, 0.2)

    tab = ("Tableaux et coffrets", "TABL")
    for rows, p in ((1, 24.90), (2, 39.80), (3, 59.90), (4, 79.00)):
        add(f"VLT-COF-{rows}R13", f"Coffret électrique {rows} rangée{'s' if rows > 1 else ''} 13 modules IP30", "Voltis", *tab, "PCE", 1, p, 1.0 + rows * 0.6)
    for rows, p in ((2, 52.00), (3, 74.00), (4, 98.00)):
        add(f"VLT-COF-{rows}R13-P", f"Coffret électrique {rows} rangées 13 modules avec porte", "Voltis", *tab, "PCE", 1, p, 1.6 + rows * 0.7)
    for size, p in (("T2", 189.00), ("T3", 249.00), ("T4", 329.00), ("T5", 409.00)):
        add(f"VLT-TAB-PRE-{size}", f"Tableau électrique pré-équipé {size} (ID + disjoncteurs, logement {size})", "Voltis", *tab, "PCE", 1, p, 6.0)
    add("VLT-PEI-1PN-13", "Peigne d'alimentation 1P+N 13 modules", "Voltis", *tab, "PCE", 10, 8.90, 0.1)
    add("VLT-PEI-3PN-57", "Peigne d'alimentation 3P+N 57 modules", "Voltis", *tab, "PCE", 1, 29.00, 0.4)
    add("VLT-PEI-VERT", "Peigne d'alimentation vertical 2 rangées", "Voltis", *tab, "PCE", 10, 6.20, 0.1)
    add("VLT-BOR-TERRE-15", "Bornier de terre 15 trous", "Voltis", *tab, "PCE", 10, 7.80, 0.1)
    add("VLT-BOR-REP-4P", "Répartiteur modulaire 4P 125A", "Voltis", *tab, "PCE", 1, 39.00, 0.5)
    add("VLT-OBT-5M", "Obturateur 5 modules", "Voltis", *tab, "PCE", 10, 1.20, 0.02)
    add("VLT-GTL-13", "Gaine technique logement GTL 13 modules 2,6 m", "Voltis", *tab, "PCE", 1, 159.00, 9.0)
    add("VLT-ARM-IND-600", "Armoire industrielle métallique IP55 600×400×200 mm", "Voltis", *tab, "PCE", 1, 268.00, 14.0)
    add("VLT-COF-ETA-2R", "Coffret étanche IP65 2 rangées 24 modules", "Voltis", *tab, "PCE", 1, 89.00, 2.2)
    add("VLT-COF-ETA-4R", "Coffret étanche IP65 4 rangées 48 modules", "Voltis", *tab, "PCE", 1, 159.00, 3.8)

    dom = ("Domotique", "DOMO")
    add("AMP-TH-CONNECT-V1", "Thermostat connecté Wi-Fi (V1)", "Ampera", *dom, "PCE", 1, 119.00, 0.3, "discontinued", "AMP-TH-CONNECT-V2")
    for sku, desc, p in [
        ("AMP-TH-CONNECT-V2", "Thermostat connecté Wi-Fi V2", 129.00),
        ("AMP-MOD-VR", "Micromodule volet roulant Zigbee", 49.00),
        ("AMP-MOD-ECL", "Micromodule éclairage Zigbee", 42.00),
        ("AMP-MOD-VAR", "Micromodule variateur Zigbee", 52.00),
        ("AMP-MOD-FP", "Micromodule fil pilote Zigbee", 49.00),
        ("AMP-PASS-HUB", "Passerelle domotique Zigbee/Wi-Fi", 139.00),
        ("AMP-DET-MVT", "Détecteur de mouvement sans fil", 39.00),
        ("AMP-DET-OUV", "Détecteur d'ouverture sans fil", 24.00),
        ("AMP-DET-FUM", "Détecteur de fumée connecté", 34.00),
        ("AMP-DET-PRES-PL", "Détecteur de présence plafond 360°", 54.00),
        ("AMP-PRI-CON", "Prise connectée 16A avec mesure de consommation", 29.90),
        ("AMP-INT-SF", "Interrupteur sans fil sans pile", 36.00),
        ("AMP-TELECOM-4B", "Télécommande sans fil 4 boutons", 29.00),
        ("AMP-SIR-INT", "Sirène intérieure connectée", 59.00),
        ("AMP-CAM-INT", "Caméra intérieure Wi-Fi", 79.00),
        ("AMP-TETE-THERMO", "Tête thermostatique connectée", 59.00),
        ("AMP-COMPT-MOD", "Compteur d'énergie modulaire Wi-Fi", 89.00),
        ("AMP-INT-CREP", "Interrupteur crépusculaire modulaire", 46.00),
        ("AMP-PROG-FP6", "Programmateur fil pilote 6 zones", 98.00),
        ("AMP-VISIO-KIT", "Kit visiophone couleur écran 7 pouces", 189.00),
        ("AMP-CARILLON", "Carillon sans fil", 32.00),
    ]:
        add(sku, desc, "Ampera", *dom, "PCE", 1, p, 0.3)

    vdi = ("VDI", "VDI")
    add("KBL-CAT5E-UTP-305", "Câble cat5e U/UTP 4 paires touret 305 m", "Kabelor", *vdi, "ROL", 1, 99.00, 9.0, "discontinued", "KBL-CAT6-FUTP-305")
    add("KBL-CAT6-FUTP-305", "Câble cat6 F/UTP 4 paires LSOH touret 305 m", "Kabelor", *vdi, "ROL", 1, 189.00, 12.0)
    add("KBL-CAT6A-SFTP-500", "Câble cat6A S/FTP LSOH touret 500 m", "Kabelor", *vdi, "ROL", 1, 498.00, 28.0)
    add("KBL-COAX-17VATC-100", "Câble coaxial 17 VATC couronne 100 m", "Kabelor", *vdi, "ROL", 1, 54.00, 4.0)
    for n, p in ((1, 3.20), (2, 4.10), (3, 4.90), (5, 6.80)):
        add(f"AMP-CRD-C6-{n}M", f"Cordon de brassage RJ45 cat6 S/FTP {n} m gris", "Ampera", *vdi, "PCE", 10, p, 0.05 * n)
    add("AMP-NOY-RJ45-C6", "Noyau RJ45 cat6 STP", "Ampera", *vdi, "PCE", 10, 7.40, 0.02)
    add("AMP-NOY-RJ45-C6A", "Noyau RJ45 cat6A STP", "Ampera", *vdi, "PCE", 10, 9.90, 0.02)
    add("AMP-PRI-RJ45-SAIL", "Prise RJ45 cat6 en saillie", "Ampera", *vdi, "PCE", 10, 8.20, 0.05)
    add("AMP-PTO-1F", "Prise terminale optique PTO 1 fibre", "Ampera", *vdi, "PCE", 1, 14.90, 0.1)
    add("AMP-COF-COM-G2", "Coffret de communication grade 2TV 13 modules", "Ampera", *vdi, "PCE", 1, 159.00, 2.5)
    add("AMP-COF-COM-G3", "Coffret de communication grade 3TV 13 modules", "Ampera", *vdi, "PCE", 1, 279.00, 3.0)
    add("AMP-BAIE-19-12U", "Baie de brassage 19 pouces 12U 600×450 mm", "Ampera", *vdi, "PCE", 1, 249.00, 18.0)
    add("AMP-PAN-24-C6", "Panneau de brassage 24 ports cat6 STP 1U", "Ampera", *vdi, "PCE", 1, 89.00, 1.2)
    add("AMP-SWITCH-8P", "Switch 8 ports Gigabit pour coffret", "Ampera", *vdi, "PCE", 1, 49.00, 0.4)
    add("AMP-PDU-8", "Bandeau 8 prises 19 pouces", "Ampera", *vdi, "PCE", 1, 39.00, 1.0)
    return items


# Declared-compatible substitutes: (sku, substitute, compatibility, bidirectional)
_SUBSTITUTES = [
    ("VLT-DJ16-1P", "AMP-DJ16-1P", 0.97, True),
    ("VLT-DJ2-1P", "AMP-DJ2-1P", 0.96, True),
    ("VLT-DJ6-1P", "AMP-DJ6-1P", 0.96, True),
    ("VLT-DJ10-1P", "AMP-DJ10-1P", 0.96, True),
    ("VLT-DJ20-1P", "AMP-DJ20-1P", 0.96, True),
    ("VLT-DJ25-1P", "AMP-DJ25-1P", 0.96, True),
    ("VLT-DJ32-1P", "AMP-DJ32-1P", 0.96, True),
    ("VLT-DJ16-3P", "AMP-DJ16-3P", 0.95, True),
    ("VLT-DJ32-3P", "AMP-DJ32-3P", 0.95, True),
    ("VLT-ID40-30", "AMP-ID40-30", 0.96, True),
    ("VLT-ID63-30", "AMP-ID63-30", 0.96, True),
    ("VLT-ID40-30A", "AMP-ID40-30A", 0.96, True),
    ("LMX-PL600-40W", "LMX-PL600-36W-G2", 0.95, False),
    ("VLT-PF-T2-20KA", "VLT-PF-T2-40KA", 0.93, False),
    ("LMX-SP5W-2700", "LMX-SP6W-2700", 0.92, False),
    ("AMP-TH-CONNECT-V1", "AMP-TH-CONNECT-V2", 0.98, False),
    ("KBL-CAT5E-UTP-305", "KBL-CAT6-FUTP-305", 0.90, False),
]


def _slug(name: str) -> str:
    ascii_name = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    stop = {"sas", "sarl", "ltd", "sl", "bv", "sprl", "de", "des", "et", "ets", "la", "le", "les", "cie", "fils", "ville"}
    words = ["".join(ch for ch in w if ch.isalnum()) for w in ascii_name.replace("'", " ").replace("-", " ").split()]
    words = [w for w in words if w and w not in stop]
    return "-".join(words[:2]) or "client"


def _ean13(rng: random.Random, used: set[str]) -> str:
    while True:
        body = "376" + "".join(rng.choice("0123456789") for _ in range(9))
        total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(body))
        code = body + str((10 - total % 10) % 10)
        if code not in used:
            used.add(code)
            return code


# --------------------------------------------------------------------------- parties

_NOTABLE_CUSTOMERS: list[dict[str, Any]] = [
    dict(partyId="C-10021", name="Électricité Martin SARL", email="commandes@elec-martin.example", language="fr",
         entity="FR01", country="FR", city="Lyon", postalCode="69003", street="12 rue de la Villette",
         segment="Installateur électricien", contactName="Sophie Martin", accountManager="Claire Dubois",
         creditLimit=150000.0, exposure=42300.0, preferredSite="LYS"),
    dict(partyId="C-10045", name="Bati-Pro Distribution", email="achats@batipro.example", language="fr",
         entity="FR01", country="FR", city="Grenoble", postalCode="38100", street="45 avenue Jean Perrot",
         segment="Négoce bâtiment", contactName="Julien Ferrand", accountManager="Thomas Girard",
         creditLimit=120000.0, exposure=35400.0, preferredSite="LYS"),
    dict(partyId="C-10078", name="Installelec Rhône", email="appro@installelec-rhone.example", language="fr",
         entity="FR01", country="FR", city="Saint-Priest", postalCode="69800", street="8 rue du Dauphiné",
         segment="Installateur électricien", contactName="Nicolas Garnier", accountManager="Claire Dubois",
         creditLimit=250000.0, exposure=61000.0, preferredSite="LYS",
         acceptsPartialDelivery=True, allowAutoSubstitution=False),
    dict(partyId="C-10112", name="Habitat Énergie Services", email="commandes@habitat-energie.example", language="fr",
         entity="FR01", country="FR", city="Bobigny", postalCode="93000", street="27 rue de Paris",
         segment="Rénovation énergétique", contactName="Amélie Roux", accountManager="Nadia Benali",
         creditLimit=60000.0, exposure=48000.0, preferredSite="PNO"),
    dict(partyId="C-10150", name="Groupe Hospitalier Saint-Luc", email="services.techniques@gh-saintluc.example",
         language="fr", entity="FR01", country="FR", city="Lyon", postalCode="69007", street="20 quai Claude Bernard",
         segment="Santé - services techniques", contactName="Philippe Lambert", accountManager="Marc Rousseau",
         creditLimit=200000.0, exposure=38500.0, preferredSite="LYS"),
    dict(partyId="C-20003", name="Instalaciones Levante S.L.", email="pedidos@inst-levante.example", language="es",
         entity="ES01", country="ES", city="Valencia", postalCode="46014", street="Calle de San Vicente Mártir 210",
         segment="Instalador eléctrico", contactName="Javier Martínez", accountManager="Laura Fernández",
         creditLimit=90000.0, exposure=21800.0, preferredSite="MRS"),
    dict(partyId="C-30007", name="Northbridge Facilities Ltd", email="orders@northbridge-fm.example", language="en",
         entity="FR01", country="GB", city="London", postalCode="EC2A 4NE", street="88 Worship Street",
         segment="Facility management", contactName="Oliver Hughes", accountManager="Nadia Benali",
         creditLimit=110000.0, exposure=27600.0, preferredSite="PNO"),
]

# (name, city, postal code, country, language, entity, segment, contact)
_GENERATED_CUSTOMERS = [
    ("Lumière & Courant SAS", "Grenoble", "38000", "FR", "fr", "FR01", "Installateur électricien", "Hélène Masson"),
    ("Elec Services Dauphiné", "Valence", "26000", "FR", "fr", "FR01", "Installateur électricien", "Bruno Chevalier"),
    ("Atelier Électrique Provençal", "Aix-en-Provence", "13090", "FR", "fr", "FR01", "Installateur électricien", "Marion Blanc"),
    ("SEMI Électricité", "Marseille", "13015", "FR", "fr", "FR01", "Électricité industrielle", "Yannick Ferri"),
    ("Réseaux & Tableaux Normands", "Rouen", "76000", "FR", "fr", "FR01", "Tableautier", "Pascal Lemoine"),
    ("Électro Bretagne Installation", "Rennes", "35000", "FR", "fr", "FR01", "Installateur électricien", "Gwenaëlle Le Goff"),
    ("Domelec Habitat", "Lille", "59000", "FR", "fr", "FR01", "Rénovation énergétique", "Antoine Delattre"),
    ("Courant Fort Ingénierie", "Nanterre", "92000", "FR", "fr", "FR01", "Bureau d'études", "Isabelle Morel"),
    ("Éclairage Pro Méditerranée", "Toulon", "83000", "FR", "fr", "FR01", "Éclairagiste", "Fabrice Giraud"),
    ("Alpes Électricité Bâtiment", "Annecy", "74000", "FR", "fr", "FR01", "Installateur électricien", "Céline Perret"),
    ("Bourgogne Câblage", "Dijon", "21000", "FR", "fr", "FR01", "Câbleur VDI", "Stéphane Bernard"),
    ("Ateliers Fabre Électricité", "Montpellier", "34000", "FR", "fr", "FR01", "Installateur électricien", "Laurent Fabre"),
    ("Garnier & Fils Électricité", "Saint-Étienne", "42000", "FR", "fr", "FR01", "Installateur électricien", "Michel Garnier"),
    ("Energ'Install Occitanie", "Toulouse", "31000", "FR", "fr", "FR01", "Rénovation énergétique", "Sarah Castel"),
    ("Électricité Générale Vidal", "Nîmes", "30000", "FR", "fr", "FR01", "Installateur électricien", "Robert Vidal"),
    ("Tertiaire Elec Île-de-France", "Saint-Denis", "93200", "FR", "fr", "FR01", "Électricité tertiaire", "Karine Petit"),
    ("Clim'Elec Services", "Avignon", "84000", "FR", "fr", "FR01", "Multitechnique", "Olivier Mercier"),
    ("Loire Électro Maintenance", "Nantes", "44000", "FR", "fr", "FR01", "Maintenance", "Damien Guérin"),
    ("Volt Rénovation", "Clermont-Ferrand", "63000", "FR", "fr", "FR01", "Rénovation énergétique", "Élodie Faure"),
    ("Ets Perrin Électricité", "Villefranche-sur-Saône", "69400", "FR", "fr", "FR01", "Installateur électricien", "Gilles Perrin"),
    ("Maintenance Industrielle Rhône-Alpes", "Vénissieux", "69200", "FR", "fr", "FR01", "Maintenance industrielle", "Thierry Boyer"),
    ("Électricité Lefèvre", "Amiens", "80000", "FR", "fr", "FR01", "Installateur électricien", "François Lefèvre"),
    ("Habitat Lumière Concept", "Bordeaux", "33000", "FR", "fr", "FR01", "Éclairagiste", "Nathalie Dumas"),
    ("Lyon Domotique Services", "Lyon", "69006", "FR", "fr", "FR01", "Domotique", "Mehdi Saïdi"),
    ("Provence Réseaux VDI", "Marseille", "13008", "FR", "fr", "FR01", "Câbleur VDI", "Audrey Rinaldi"),
    ("Résidences Azur Gestion", "Nice", "06000", "FR", "fr", "FR01", "Bailleur / gestion immobilière", "Patrick Ciotti"),
    ("Ville de Saint-Fons - Services Techniques", "Saint-Fons", "69190", "FR", "fr", "FR01", "Collectivité", "Sylvie Arnaud"),
    ("Dauphiné Éclairage Public", "Voiron", "38500", "FR", "fr", "FR01", "Éclairage public", "Jérôme Bouvier"),
    ("Électricité Dubois & Cie SPRL", "Liège", "4000", "BE", "fr", "FR01", "Installateur électricien", "Christophe Dubois"),
    ("Elektro Vandamme BV", "Gent", "9000", "BE", "fr", "FR01", "Installateur électricien", "Pieter Vandamme"),
    ("Electro Instal Catalunya S.L.", "Barcelona", "08019", "ES", "es", "ES01", "Instalador eléctrico", "Marta Puig"),
    ("Montajes Eléctricos Aragón S.L.", "Zaragoza", "50014", "ES", "es", "ES01", "Instalador eléctrico", "Diego Lacasa"),
    ("Brightline Electrical Contractors Ltd", "Manchester", "M1 2HF", "GB", "en", "FR01", "Electrical contractor", "Emma Clarke"),
]

_STREETS = ["rue de l'Industrie", "avenue des Frères Lumière", "chemin des Platanes", "rue Pasteur",
            "boulevard de la République", "rue du Commerce", "allée des Artisans", "rue Jean Jaurès",
            "impasse des Ateliers", "route de Grenoble", "zone d'activités Les Bruyères", "rue Gustave Eiffel"]
_ACCOUNT_MANAGERS = ["Claire Dubois", "Thomas Girard", "Nadia Benali", "Marc Rousseau"]
_EMAIL_PREFIX = ["commandes", "achats", "appro", "contact", "adv"]

SUPPLIERS = [
    dict(partyId="S-500", name="Voltis Industrie", email="adv@voltis-industrie.example", brand="Voltis",
         contactName="Agnès Moulin", city="Grenoble", postalCode="38000", country="FR"),
    dict(partyId="S-501", name="Ampera France", email="adv@ampera-france.example", brand="Ampera",
         contactName="David Kerbrat", city="Lyon", postalCode="69009", country="FR"),
    dict(partyId="S-502", name="Lumexa Lighting", email="orders@lumexa-lighting.example", brand="Lumexa",
         contactName="Inès Carvalho", city="Lille", postalCode="59000", country="FR"),
    dict(partyId="S-503", name="Kabelor Câbles", email="service.client@kabelor.example", brand="Kabelor",
         contactName="Rémi Lacroix", city="Lens", postalCode="62300", country="FR"),
]

_TECHNICIANS = [
    ("T1", "Julien Moreau", ["preventive-maintenance", "corrective-maintenance", "thermography"]),
    ("T2", "Sandrine Lopez", ["preventive-maintenance", "installation"]),
    ("T3", "Karim Haddad", ["corrective-maintenance", "installation", "thermography"]),
]

_SITE_LANES = {  # (from, to) -> (cost EUR, lead time business days)
    ("PNO", "LYS"): (180.0, 1), ("LYS", "PNO"): (180.0, 1),
    ("MRS", "LYS"): (150.0, 1), ("LYS", "MRS"): (150.0, 1),
    ("PNO", "MRS"): (240.0, 2), ("MRS", "PNO"): (240.0, 2),
}


def lane(from_site: str, to_site: str) -> tuple[float, int]:
    return _SITE_LANES[(from_site, to_site)]


# --------------------------------------------------------------------------- generator


def generate(store: Store) -> None:
    rng = random.Random(SEED)
    today = store.today
    bday = store.bday
    seed_stamp = at_time(bday(-130), 6)

    # ---- products
    used_ean: set[str] = set()
    for sku, desc, brand, cat, matkl, unit, pack, price, weight, status, successor in _catalogue():
        store.put("erp", "products", sku, {
            "sku": sku, "ean": _ean13(rng, used_ean), "description": desc, "brand": brand,
            "category": cat, "materialGroup": matkl, "unit": unit, "packSize": pack,
            "listPrice": price, "status": status, "successorSku": successor, "weightKg": weight,
            "supplierId": next(s["partyId"] for s in SUPPLIERS if s["brand"] == brand),
        }, at=seed_stamp)
    products = store.coll("erp", "products")
    active = [p for p in products.values() if p["status"] == "active"]

    for sku, sub, compat, both in _SUBSTITUTES:
        store.substitutes.setdefault(sku, []).append((sub, compat))
        if both:
            store.substitutes.setdefault(sub, []).append((sku, compat))

    # ---- customers, contracts, price lists, CRM accounts
    customers: list[dict[str, Any]] = [dict(c) for c in _NOTABLE_CUSTOMERS]
    taken = {int(c["partyId"][2:]) for c in customers}
    fr_ids = sorted(rng.sample([i for i in range(10001, 10170) if i not in taken], 28))
    es_ids, be_uk_ids = [20001, 20005], [30002, 30004, 30011]
    fr_iter, es_iter, x_iter = iter(fr_ids), iter(es_ids), iter(be_uk_ids)
    blocked_names = {"Volt Rénovation", "Électricité Lefèvre"}
    for idx, (name, city, pc, country, lang, entity, segment, contact) in enumerate(_GENERATED_CUSTOMERS):
        num = next(es_iter) if country == "ES" else next(x_iter) if country in ("BE", "GB") else next(fr_iter)
        slug = _slug(name)
        limit = rng.choice([20000, 30000, 50000, 75000, 100000, 150000])
        exposure = round(limit * rng.uniform(0.1, 0.75), -2)
        blocked = name in blocked_names
        if blocked:
            exposure = round(limit * 1.08, -2)
        site = "MRS" if pc[:2] in ("13", "83", "84", "06", "30", "34") or country == "ES" else \
            "PNO" if pc[:2] in ("59", "76", "80", "92", "93", "35", "44", "21") or country in ("BE", "GB") else "LYS"
        customers.append(dict(
            partyId=f"C-{num}", name=name, email=f"{rng.choice(_EMAIL_PREFIX)}@{slug}.example", language=lang,
            entity=entity, country=country, city=city, postalCode=pc,
            street=f"{rng.randint(2, 140)} {rng.choice(_STREETS)}", segment=segment, contactName=contact,
            accountManager=_ACCOUNT_MANAGERS[idx % len(_ACCOUNT_MANAGERS)], creditLimit=float(limit),
            exposure=float(exposure), preferredSite=site, blocked=blocked, keyAccount=idx < 4,
        ))

    customers.sort(key=lambda c: c["partyId"])
    for n, c in enumerate(customers):
        key = c["partyId"] in KEY_PARTIES or c.get("keyAccount", False)
        tier = "key-account" if key else ("occasional" if n % 5 == 0 else "standard")
        record = {
            "partyId": c["partyId"], "name": c["name"], "type": "business-customer", "entity": c["entity"],
            "language": c["language"], "segment": c["segment"], "email": c["email"],
            "contactName": c["contactName"], "accountManager": c["accountManager"],
            "street": c["street"], "postalCode": c["postalCode"], "city": c["city"], "country": c["country"],
            "creditLimit": c["creditLimit"], "exposure": c["exposure"], "blocked": c.get("blocked", False),
            "tier": tier, "currency": "EUR",
        }
        store.put("erp", "customers", c["partyId"], record, at=seed_stamp)
        contract = {
            "contractId": f"CTR-2026-{100 + n:04d}",
            "priceListId": f"PL-{c['partyId']}" if key else f"PL-STD-{tier.upper()}",
            "paymentTerms": "45 jours fin de mois" if c["entity"] == "FR01" else "60 días fecha factura",
            "incoterm": "DAP",
            "currency": "EUR",
            "allowAutoSubstitution": c.get("allowAutoSubstitution", key and n % 2 == 0),
            "acceptsPartialDelivery": c.get("acceptsPartialDelivery", n % 3 != 0),
            "preferredSite": c["preferredSite"],
            "slaHours": 4 if key else 8 if tier == "standard" else 24,
            "tier": tier,
            "serviceContracts": [],
        }
        if c["partyId"] == "C-10150":
            contract["serviceContracts"] = [{
                "contractId": "SVC-2026-031", "type": "maintenance", "status": "active",
                "scope": "Maintenance préventive des tableaux électriques (TGBT et tableaux divisionnaires)",
                "eligibleServices": ["preventive-maintenance", "thermography"],
                "validFrom": f"{today.year}-01-01", "validUntil": f"{today.year + 1}-06-30",
                "visitsPerYear": 2,
            }]
        store.contracts[c["partyId"]] = contract
        if key:
            prices = {p["sku"]: round(p["listPrice"] * rng.uniform(0.82, 0.92), 2) for p in products.values()}
            store.price_lists[c["partyId"]] = {"factor": 0.87, "prices": prices}
        else:
            store.price_lists[c["partyId"]] = {"factor": round(rng.uniform(0.90, 0.98), 3), "prices": {}}
        store.put("crm", "accounts", c["partyId"], {
            "partyId": c["partyId"], "name": c["name"], "segment": c["segment"], "city": c["city"],
            "country": c["country"], "accountManager": c["accountManager"], "contactName": c["contactName"],
            "email": c["email"], "tier": tier, "orderIds": [],
        }, at=seed_stamp)

    store.price_lists["C-10078"]["prices"]["VLT-DJ16-1P"] = 8.45
    store.price_lists["C-10045"]["prices"]["KBL-RO2V-3G2.5-100"] = 112.40
    store.price_lists["C-10045"]["prices"]["VLT-ID40-30"] = 39.90

    for n, s in enumerate(SUPPLIERS):
        store.suppliers[s["partyId"]] = {
            "partyId": s["partyId"], "name": s["name"], "type": "supplier", "entity": "FR01", "language": "fr",
            "segment": "Fournisseur fabricant", "email": s["email"], "contactName": s["contactName"],
            "accountManager": "Service achats", "city": s["city"], "postalCode": s["postalCode"],
            "country": s["country"], "brand": s["brand"],
        }
        store.contracts[s["partyId"]] = {
            "contractId": f"ACH-2026-{n + 1:03d}", "priceListId": f"PL-ACH-{s['partyId']}",
            "paymentTerms": "60 jours fin de mois", "incoterm": "DAP", "currency": "EUR",
            "allowAutoSubstitution": False, "acceptsPartialDelivery": True, "preferredSite": "LYS",
            "slaHours": 48, "tier": "supplier", "serviceContracts": [],
        }

    # ---- stock
    for p in products.values():
        for site in SITES:
            if p["status"] == "discontinued":
                free, allocated = rng.randint(0, 30), rng.randint(0, 10)
            elif p["unit"] == "ROL" or p["listPrice"] > 150:
                free, allocated = rng.randint(320, 900), rng.randint(0, 60)
            else:
                free, allocated = rng.randint(600, 4200), rng.randint(0, 260)
            store.put("wms", "stock", f"{p['sku']}@{site}", {
                "sku": p["sku"], "site": site, "description": p["description"], "onHand": free + allocated,
                "allocated": allocated, "inTransit": 0, "bin": f"{site}-{rng.choice('ABCDEFG')}{rng.randint(1, 40):02d}-{rng.randint(1, 6)}",
            }, at=seed_stamp)

    def set_stock(sku: str, site: str, on_hand: int, allocated: int) -> None:
        rec = store.stock(sku, site)
        rec["onHand"], rec["allocated"] = on_hand, allocated

    set_stock("VLT-DJ16-1P", "LYS", 48, 48)
    set_stock("VLT-DJ16-1P", "PNO", 560, 60)
    set_stock("VLT-DJ16-1P", "MRS", 150, 30)
    set_stock("AMP-DJ16-1P", "LYS", 2520, 120)
    set_stock("LMX-PL600-40W", "LYS", 12, 0)
    set_stock("LMX-PL600-40W", "PNO", 4, 4)
    set_stock("LMX-PL600-40W", "MRS", 6, 0)

    # ---- historical orders 4300..4599
    party_ids = [c["partyId"] for c in customers]
    weights = [6 if pid in KEY_PARTIES else 2 if store.contracts[pid]["tier"] == "key-account" else 1 for pid in party_ids]
    orders = store.coll("erp", "orders")
    explicit_ids = {"4390", "4471", "4502", "4510", "4512"}

    def make_lines(party_id: str, site: str, promised: dt.date, picks: list[tuple[str, int]]) -> list[dict[str, Any]]:
        lines = []
        for i, (sku, qty) in enumerate(picks, start=1):
            prod = products[sku]
            price = store.contract_price(party_id, sku)
            lines.append({
                "lineNo": i * 10, "sku": sku, "description": prod["description"], "quantity": qty,
                "unit": prod["unit"], "unitPrice": price, "amount": round(qty * price, 2), "site": site,
                "promisedDate": promised.isoformat(), "allocatedQty": 0, "backorderQty": 0,
            })
        return lines

    def random_picks() -> list[tuple[str, int]]:
        chosen = rng.sample(active, rng.randint(1, 6))
        return [(p["sku"], p["packSize"] * rng.randint(1, 8) if p["packSize"] > 1 else rng.randint(1, 12)) for p in chosen]

    tracking_used: set[str] = {"TA-88213457"}

    def tracking() -> str:
        while True:
            code = f"TA-88{rng.randint(100000, 999999)}"
            if code not in tracking_used:
                tracking_used.add(code)
                return code

    for oid in range(4300, 4600):
        party_id = rng.choices(party_ids, weights)[0]
        picks = random_picks()
        back = max(1, int((4600 - oid) * 0.42))
        if str(oid) in explicit_ids:
            continue
        day = bday(-back)
        roll = rng.random()
        if back >= 12:
            status = "invoiced" if roll < 0.92 else "cancelled" if roll < 0.97 else "delivered"
        elif back >= 5:
            status = "delivered" if roll < 0.5 else "invoiced" if roll < 0.95 else "cancelled"
        elif back >= 2:
            status = "shipped" if roll < 0.6 else "delivered"
        else:
            status = "confirmed" if roll < 0.4 else "picking" if roll < 0.8 else "shipped"
        site = store.contracts[party_id]["preferredSite"]
        delivery = store.bday(-back + 2) if status not in ("confirmed", "picking") else bday(1)
        lines = make_lines(party_id, site, delivery, picks)
        _add_order(store, rng, str(oid), party_id, day, status, lines, site, delivery,
                   [tracking()] if status in ("shipped", "delivered", "invoiced") else [],
                   at_time(day, rng.randint(6, 15), rng.randint(0, 59)))

    # notable orders
    def notable(oid, party_id, day_offset, status, picks, delivery, shipments, hour=9):
        site = store.contracts[party_id]["preferredSite"]
        day = bday(day_offset)
        lines = make_lines(party_id, site, delivery, picks)
        return _add_order(store, rng, oid, party_id, day, status, lines, site, delivery, shipments, at_time(day, hour, 12))

    o4390 = notable("4390", "C-10045", -8, "delivered",
                    [("KBL-RO2V-3G2.5-100", 4), ("VLT-ID40-30", 12), ("KBL-ICTA-20-100", 10)],
                    bday(-4), ["TA-88177420"])
    tracking_used.add("TA-88177420")
    o4390["deliveredAt"] = at_time(bday(-4), 10, 42).isoformat().replace("+00:00", "Z")
    o4390["clientReference"] = "BP-CMD-2026-1187"
    o4471 = notable("4471", "C-10021", -3, "shipped",
                    [("VLT-DJ20-1P", 48), ("VLT-ID40-30A", 12), ("KBL-H07VU-2.5-BL-100", 6), ("AMP-CEL-PC-BL", 60)],
                    bday(1), ["TA-88213457"])
    o4471["eta"] = bday(1).isoformat()
    o4471["clientReference"] = "EM-2026-0915"
    o4502 = notable("4502", "C-10021", -1, "picking",
                    [("LMX-PL600-36W-G2", 24), ("VLT-COF-3R13-P", 2), ("KBL-ICTA-20-100", 8), ("VLT-DJ16-3P", 4)],
                    bday(1), [], hour=14)
    o4502["clientReference"] = "EM-2026-0931"
    o4510 = notable("4510", "C-10078", -6, "confirmed",
                    [("VLT-ID40-30", 120), ("VLT-DJ20-1P", 96), ("VLT-COF-4R13", 10)], bday(4), [])
    o4510["clientReference"] = "IR-PO-55821"
    o4512 = notable("4512", "C-10045", -5, "confirmed",
                    [("VLT-ID40-30", 60), ("KBL-RO2V-3G1.5-100", 10)], bday(5), [])
    o4512["clientReference"] = "BP-CMD-2026-1203"
    for o in (o4510, o4512):
        o["lines"][0]["backorderQty"] = o["lines"][0]["quantity"]
        o["supplySource"] = "PO-77810"

    # ---- picking tasks
    for o in sorted(orders.values(), key=lambda r: r["_seq"]):
        if o["status"] in ("confirmed", "picking"):
            started = at_time(today, 7, 40) if o["orderId"] == "4502" else None
            _add_picking(store, o, "picking" if o["status"] == "picking" else "planned",
                         started or (at_time(bday(0), 7, rng.randint(0, 59)) if o["status"] == "picking" else None),
                         at=dt.datetime.fromisoformat(o["_createdAt"].replace("Z", "+00:00")))

    # ---- invoices
    inv_no = 8600
    for o in sorted(orders.values(), key=lambda r: (r["date"], r["_seq"])):
        if o["status"] != "invoiced" and not (o["status"] == "delivered" and o["orderId"] != "4390" and rng.random() < 0.5):
            continue
        if inv_no == 8812:
            inv_no += 1
        _add_invoice(store, f"INV-2026-{inv_no:05d}", o, dt.date.fromisoformat(o["deliveryDate"]), [])
        inv_no += 1
    freight = {"lineNo": 900, "sku": "FRAIS-TRANSPORT",
               "description": "Transport couronnes de câble (quote-part 46,90 € par couronne)",
               "quantity": 4, "unit": "ROL", "unitPrice": 46.90, "amount": 187.60, "relatedSku": "KBL-RO2V-3G2.5-100"}
    _add_invoice(store, "INV-2026-08812", o4390, bday(-4), [freight])
    store.counters["invoice"] = inv_no

    # ---- credit notes (historical, posted)
    invoices = sorted(store.coll("erp", "invoices").values(), key=lambda r: r["_seq"])
    for n, inv in enumerate(rng.sample(invoices[:-1], 6)):
        amount = round(inv["total"] * rng.uniform(0.03, 0.15), 2)
        store.put("erp", "credit-notes", f"CN-2026-{410 + n:05d}", {
            "creditNoteId": f"CN-2026-{410 + n:05d}", "invoiceId": inv["invoiceId"], "orderId": inv["orderId"],
            "partyId": inv["partyId"], "customerName": inv["customerName"], "amount": amount, "currency": "EUR",
            "reason": rng.choice(["Produit endommagé à la livraison", "Erreur de prix facturé", "Retour marchandise",
                                  "Livraison incomplète"]),
            "status": "posted", "date": inv["date"],
        }, at=at_time(dt.date.fromisoformat(inv["date"]), 15))
    store.counters["credit_note"] = 416

    # ---- purchase orders
    po_ids = [f"PO-{n}" for n in range(77790, 77830, 2)]
    if "PO-77810" not in po_ids:
        po_ids.append("PO-77810")
    for po_id in sorted(po_ids):
        if po_id == "PO-77810":
            prod, qty, site, ordered, confirmed, status = products["VLT-ID40-30"], 2000, "LYS", bday(-12), bday(3), "confirmed"
            pegged = ["4510", "4512"]
        else:
            prod = rng.choice(active)
            qty = prod["packSize"] * rng.randint(20, 150) if prod["packSize"] > 1 else rng.randint(40, 400)
            site = rng.choice(SITES)
            ordered = bday(-rng.randint(4, 30))
            confirmed = store.bday(rng.randint(-8, 12))
            status = "received" if confirmed < today else rng.choice(["confirmed", "confirmed", "open"])
            pegged = []
        supplier = store.suppliers[prod["supplierId"]]
        store.put("erp", "purchase-orders", po_id, {
            "poId": po_id, "supplierId": supplier["partyId"], "supplierName": supplier["name"],
            "sku": prod["sku"], "description": prod["description"], "quantity": qty,
            "unitPrice": round(prod["listPrice"] * 0.62, 2), "value": round(qty * prod["listPrice"] * 0.62, 2),
            "currency": "EUR", "site": site, "orderDate": ordered.isoformat(),
            "requestedDate": confirmed.isoformat() if po_id == "PO-77810" else store.bday(rng.randint(-8, 10)).isoformat(),
            "confirmedDate": confirmed.isoformat(), "status": status, "peggedOrders": pegged, "history": [],
        }, at=at_time(ordered, 10, rng.randint(0, 59)))

    # ---- transfers
    for n in range(12):
        prod = rng.choice(active)
        src, dst = rng.sample(SITES, 2)
        day = bday(-rng.randint(2, 40))
        cost, lead = lane(src, dst)
        qty = prod["packSize"] * rng.randint(5, 40) if prod["packSize"] > 1 else rng.randint(10, 60)
        tid = f"TR-{100200 + n * 3}"
        store.put("wms", "transfers", tid, {
            "transferId": tid, "sku": prod["sku"], "description": prod["description"], "quantity": qty,
            "fromSite": src, "toSite": dst, "status": "received",
            "eta": add_business_days(day, lead).isoformat(), "cost": cost, "clientReference": None,
            "requestId": None,
        }, at=at_time(day, 8, rng.randint(0, 59)))
    store.counters["transfer"] = 100240

    # ---- CRM interactions
    templates = [
        ("call", "phone", "Relance devis éclairage LED tertiaire", "closed"),
        ("email", "email", "Demande de délai sur commande {order}", "closed"),
        ("visit", "onsite", "Visite chantier - point besoins du trimestre", "closed"),
        ("quote", "email", "Devis tableaux pré-équipés programme logements", "closed"),
        ("case", "email", "Écart de facturation sur {invoice}", "open"),
        ("call", "phone", "Question disponibilité disjoncteurs Voltis", "closed"),
        ("meeting", "teams", "Revue trimestrielle du compte", "closed"),
        ("email", "email", "Mise à jour des conditions tarifaires {year}", "closed"),
        ("case", "phone", "Retour produit défectueux (lot {order})", "closed"),
        ("call", "phone", "Demande de formation domotique Ampera", "closed"),
    ]
    by_party: dict[str, list[dict[str, Any]]] = {}
    for o in orders.values():
        by_party.setdefault(o["partyId"], []).append(o)
    invoice_by_party: dict[str, list[str]] = {}
    for inv in store.coll("erp", "invoices").values():
        invoice_by_party.setdefault(inv["partyId"], []).append(inv["invoiceId"])
    for n in range(60):
        party_id = rng.choices(party_ids, weights)[0]
        kind, channel, subject, status = rng.choice(templates)
        if status == "open" and party_id in KEY_PARTIES:
            status = "closed"
        party_orders = by_party.get(party_id) or [rng.choice(list(orders.values()))]
        subject = subject.format(order=rng.choice(party_orders)["orderId"],
                                 invoice=rng.choice(invoice_by_party.get(party_id, ["INV-2026-08601"])),
                                 year=today.year + 1)
        day = bday(-rng.randint(1, 60))
        _add_interaction(store, f"INT-{20000 + n * 7}", party_id, kind, channel, subject, status,
                         at_time(day, rng.randint(7, 16), rng.randint(0, 59)))
    store.counters["interaction"] = 20420

    # ---- ITSM tickets
    tickets = [
        ("Portail client : erreur 500 à la connexion", "it", "high", "it-support"),
        ("Imprimante d'étiquettes quai 3 hors service", "it", "normal", "it-support"),
        ("Scanner WMS LYS ne synchronise plus", "it", "high", "it-support"),
        ("Accès VPN pour nouvel ADV", "it", "low", "it-support"),
        ("Demande de licence Teams pour intérimaire", "it", "low", "it-support"),
        ("Fuite toiture zone stockage PNO", "facility", "high", "facility"),
        ("Remplacement néons bureau ADV Lyon", "facility", "low", "facility"),
        ("Contrôle annuel des extincteurs MRS", "facility", "normal", "facility"),
        ("Maintenance préventive TGBT bâtiment B", "maintenance", "normal", "field-service"),
        ("Intervention thermographie tableaux divisionnaires", "maintenance", "normal", "field-service"),
        ("Dépannage éclairage parking", "maintenance", "high", "field-service"),
        ("Demande de reprise d'emballages", "service-request", "low", "logistics"),
        ("Demande de duplicata de facture", "service-request", "low", "billing"),
        ("Mise à jour coordonnées de livraison", "service-request", "normal", "order-management"),
        ("Badge d'accès quai perdu", "facility", "low", "facility"),
    ]
    assignees = {"it-support": "Support IT", "facility": "Services généraux", "field-service": "Maintenance terrain",
                 "logistics": "Logistique", "billing": "Comptabilité clients", "order-management": "ADV"}
    for n in range(25):
        title, cat, prio, group = tickets[n % len(tickets)] if n < len(tickets) else rng.choice(tickets)
        party_id = "C-10150" if cat == "maintenance" and n % 2 == 0 else (rng.choice(party_ids) if cat in ("maintenance", "service-request") else None)
        day = bday(-rng.randint(0, 25))
        status = "resolved" if day < bday(-10) else rng.choice(["new", "in-progress", "in-progress", "resolved"])
        tid = f"INC-{4100 + n * 3:07d}"
        store.put("itsm", "tickets", tid, {
            "ticketId": tid, "title": title, "description": f"{title}. Demande enregistrée par le centre de services.",
            "category": cat, "priority": prio, "status": status,
            "requester": store.customer(party_id)["name"] if party_id else rng.choice(
                ["ADV Lyon", "Entrepôt PNO", "Entrepôt MRS", "Direction commerciale"]),
            "partyId": party_id, "assignee": assignees[group], "requestId": None,
        }, at=at_time(day, rng.randint(7, 16), rng.randint(0, 59)))
    store.counters["ticket"] = 4200

    # ---- ITSM slots for the next 10 business days
    for d in range(1, 11):
        day = bday(d)
        for code, tech, skills in _TECHNICIANS:
            for half, (h1, m1, h2, m2) in (("AM", (7, 0, 11, 0)), ("PM", (12, 30, 16, 30))):
                slot_id = f"SLOT-{day:%Y%m%d}-{code}-{half}"
                booked = rng.random() < 0.25
                booked_by = rng.choice([p for p in party_ids if p != "C-10150"]) if booked else None
                store.put("itsm", "slots", slot_id, {
                    "slotId": slot_id, "start": at_time(day, h1, m1).isoformat().replace("+00:00", "Z"),
                    "end": at_time(day, h2, m2).isoformat().replace("+00:00", "Z"), "technician": tech,
                    "serviceTypes": skills, "status": "booked" if booked else "free", "bookedBy": booked_by,
                    "bookingId": f"SB-{9000 + d * 10 + int(code[1])}" if booked else None,
                }, at=seed_stamp)
    store.counters["booking"] = 9500
    store.counters["order"] = 4600


def _add_order(store: Store, rng: random.Random, oid: str, party_id: str, day: dt.date, status: str,
               lines: list[dict[str, Any]], site: str, delivery: dt.date, shipments: list[str],
               at: dt.datetime) -> dict[str, Any]:
    customer = store.customer(party_id)
    record = {
        "orderId": oid, "partyId": party_id, "customerName": customer["name"], "date": day.isoformat(),
        "value": round(sum(line["amount"] for line in lines), 2), "currency": "EUR", "status": status,
        "lines": lines, "deliveryDate": delivery.isoformat(), "site": site, "shipmentIds": shipments,
        "carrier": "TransAlp" if shipments else None,
        "eta": delivery.isoformat() if status == "shipped" else None, "clientReference": f"CMD-{rng.randint(10000, 99999)}",
        "deliveryMode": "single", "requestId": None, "history": [],
    }
    store.put("erp", "orders", oid, record, at=at)
    store.get("crm", "accounts", party_id)["orderIds"].append(oid)
    return record


def _add_picking(store: Store, order: dict[str, Any], status: str, started: dt.datetime | None,
                 *, at: dt.datetime | None = None, track: bool = False) -> None:
    pick_id = f"PK-{order['orderId']}"
    store.put("wms", "picking", pick_id, {
        "pickId": pick_id, "orderId": order["orderId"], "partyId": order["partyId"],
        "customerName": order["customerName"], "site": order["site"], "status": status,
        "lineCount": len(order["lines"]), "units": sum(line["quantity"] for line in order["lines"]),
        "startedAt": started.isoformat().replace("+00:00", "Z") if started else None,
    }, at=at, by_agent=track, track=track)


def _add_invoice(store: Store, inv_id: str, order: dict[str, Any], day: dt.date, extra: list[dict[str, Any]]) -> None:
    lines = [{k: line[k] for k in ("lineNo", "sku", "description", "quantity", "unit", "unitPrice", "amount")}
             for line in order["lines"]] + extra
    net = round(sum(line["amount"] for line in lines), 2)
    rate = 0.21 if store.customer(order["partyId"])["entity"] == "ES01" else 0.20
    tax = round(net * rate, 2)
    store.put("erp", "invoices", inv_id, {
        "invoiceId": inv_id, "orderId": order["orderId"], "partyId": order["partyId"],
        "customerName": order["customerName"], "date": day.isoformat(),
        "dueDate": (day + dt.timedelta(days=45)).isoformat(), "lines": lines, "total": net,
        "taxAmount": tax, "totalInclTax": round(net + tax, 2), "currency": "EUR",
        "paymentTerms": store.contracts[order["partyId"]]["paymentTerms"],
        "status": "paid" if (store.today - day).days > 45 else "open",
    }, at=at_time(day, 18))
    order.setdefault("invoiceIds", []).append(inv_id)


def _add_interaction(store: Store, iid: str, party_id: str, kind: str, channel: str, subject: str, status: str,
                     at: dt.datetime | None, *, by_agent: bool = False, track: bool = False,
                     order_id: str | None = None) -> None:
    account = store.get("crm", "accounts", party_id)
    store.put("crm", "interactions", iid, {
        "interactionId": iid, "partyId": party_id, "customerName": account["name"], "type": kind,
        "channel": channel, "subject": subject, "owner": account["accountManager"], "status": status,
        "orderId": order_id,
    }, at=at, by_agent=by_agent, track=track)
