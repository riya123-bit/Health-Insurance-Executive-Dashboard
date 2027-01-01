"""Load the claim dump, roll rows up to one record per claim, and flag unusual claims."""
import re

import numpy as np
import pandas as pd

# Only these columns are read into the dashboard. Names, addresses, PAN and bank details are dropped.
COLUMNS = {
    "Policy No.": "policy", "CCN": "claim_no", "TPA card ID of individual": "member",
    "Age of pateint": "age", "Product Name": "plan", "RO Name": "region",
    "Hospital Name": "hospital", "Disease / Ailment": "disease_text",
    "ICD code of disease": "icd", "Claimed Amount": "claimed", "Paid/liability": "incurred",
    "Status": "status", "SubStatus": "substatus", "LodgeDate": "lodged",
    "Date of Admisssion": "admitted", "Unique Count": "is_primary",
    "Fraud/Discrepency Noted": "noted", "Hospital Redflagged (YES/NO)": "redflag",
    "Period of insurance From": "pol_from", "Period of insurance To": "pol_to",
}

ICD_NAMES = {
    "A01": "Typhoid / paratyphoid", "A08": "Viral gastroenteritis", "A09": "Gastroenteritis",
    "A41": "Sepsis", "A90": "Dengue", "A94": "Viral fever (arboviral)", "B15": "Hepatitis A",
    "B17": "Other viral hepatitis", "C18": "Colon cancer", "C34": "Lung cancer",
    "C44": "Skin cancer", "C50": "Breast cancer", "C56": "Ovarian cancer",
    "D25": "Uterine fibroid", "E10": "Type 1 diabetes", "E11": "Type 2 diabetes", "E66": "Obesity", "R65": "Systemic inflammatory syndrome",
    "D00": "Carcinoma in situ (oral/GI)", "H33": "Retinal detachment", "G45": "Transient ischaemic attack",
    "J06": "Upper respiratory infection", "N40": "Enlarged prostate", "M23": "Knee ligament / meniscus",
    "H25": "Cataract (senile)", "H35": "Retinal disorders", "I10": "Hypertension",
    "I20": "Angina", "I21": "Heart attack", "I24": "Acute ischaemic heart", "I25": "Chronic ischaemic heart",
    "I50": "Heart failure", "I63": "Stroke", "J12": "Viral pneumonia", "J18": "Pneumonia",
    "J20": "Acute bronchitis", "J22": "Lower respiratory infection", "K29": "Gastritis",
    "K35": "Appendicitis", "K40": "Inguinal hernia", "K42": "Umbilical hernia",
    "K60": "Anal fissure / fistula", "K64": "Haemorrhoids", "K80": "Gallstones",
    "K81": "Cholecystitis", "K85": "Pancreatitis", "M17": "Knee osteoarthritis",
    "M25": "Joint disorders", "M54": "Back pain", "N18": "Chronic kidney disease",
    "N20": "Kidney / ureter stones", "N39": "Urinary tract infection", "N47": "Phimosis",
    "N93": "Abnormal uterine bleeding", "R10": "Abdominal pain", "R50": "Fever",
    "S42": "Shoulder / arm fracture", "S52": "Forearm fracture", "S72": "Femur fracture",
    "S82": "Lower leg fracture",
}
# Conditions where many claims per patient are expected (dialysis, chemotherapy, etc.)
RECURRING = re.compile(r"^(N18|C\d\d|Z49|Z51|D56|D57|D61|D66)")


def _excel_date(s):
    num = pd.to_numeric(s, errors="coerce")
    if num.notna().mean() > 0.5:
        return pd.to_datetime(num, unit="D", origin="1899-12-30")
    return pd.to_datetime(s, errors="coerce", dayfirst=True)


def read_table(src, name):
    name = name.lower()
    if name.endswith(".csv"):
        return pd.read_csv(src, header=None, dtype=object, low_memory=False)
    engine = "pyxlsb" if name.endswith(".xlsb") else "openpyxl"
    return pd.read_excel(src, header=None, dtype=object, engine=engine)


def load_rows(src, name):
    raw = read_table(src, name)
    header_rows = [i for i in range(min(10, len(raw)))
                   if "Policy No." in [str(v).strip() for v in raw.iloc[i]]]
    if not header_rows:
        raise ValueError("Could not find the header row (no 'Policy No.' column).")
    h = header_rows[0]
    headers = [str(v).strip() for v in raw.iloc[h]]
    missing = [c for c in COLUMNS if c not in headers]
    if missing:
        raise ValueError("Missing columns: " + ", ".join(missing))
    df = raw.iloc[h + 1:, [headers.index(c) for c in COLUMNS]].copy()
    df.columns = list(COLUMNS.values())
    for c in ("claimed", "incurred", "age", "is_primary"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    for c in ("lodged", "admitted", "pol_from", "pol_to"):
        df[c] = _excel_date(df[c])
    return df.reset_index(drop=True)


def _hospital_key(s):
    s = s.fillna("").astype(str).str.upper().str.replace(r"[^A-Z0-9]+", " ", regex=True).str.strip()
    return s.replace("", "NOT RECORDED")


def build_claims(rows):
    """One record per claim number (CCN). Amounts are summed across the claim's rows."""
    rows = rows.sort_values(["claim_no", "is_primary", "lodged"], ascending=[True, False, True])
    g = rows.groupby("claim_no", sort=False)
    c = g.head(1).set_index("claim_no").copy()
    c["claimed"] = g["claimed"].sum()
    c["incurred"] = g["incurred"].sum()
    c["lodged"] = g["lodged"].min()

    pending = rows["status"].eq("Claim Outstanding_End").groupby(rows["claim_no"]).any()
    paid = rows["status"].eq("Claim Paid").groupby(rows["claim_no"]).any()
    c["status"] = np.select([pending.reindex(c.index), paid.reindex(c.index)],
                            ["Pending", "Approved"], "Rejected / Closed")
    noted = rows["noted"].fillna("No").astype(str).str.strip()
    rank = noted.map({"Fraud": 2, "Discrepency Noted": 1}).fillna(0).groupby(rows["claim_no"]).max()
    c["noted_rank"] = rank.reindex(c.index)

    code = c["icd"].fillna("").astype(str).str.upper().str.strip().str[:3]
    valid = code.str.match(r"^[A-Z]\d\d$")
    c["icd3"] = code.where(valid, "")
    c["disease"] = code.map(ICD_NAMES).fillna("Other (ICD " + code + ")").where(valid, "Not coded")
    c["hospital"] = _hospital_key(c["hospital"]).str.title()
    c["age_group"] = pd.cut(c["age"], [-1, 17, 35, 50, 65, 200],
                            labels=["0-17", "18-35", "36-50", "51-65", "66+"]).astype(str)
    return flag_claims(c.reset_index())


def flag_claims(c):
    """Rule-based screening. A flag means 'worth a look', never 'fraud'."""
    reasons = pd.Series([[] for _ in range(len(c))], index=c.index)

    def add(mask, text):
        for i in c.index[mask]:
            reasons[i].append(text(i) if callable(text) else text)

    live = c["claimed"] > 0
    coded = live & c["disease"].ne("Not coded")
    stats = c[coded].groupby("icd3")["claimed"].agg(["median", "count"])
    median = c["icd3"].map(stats["median"].where(stats["count"] >= 20))
    add(coded & (c["claimed"] > 4 * median) & (c["claimed"] > 100000),
        lambda i: f"Claimed {c.at[i, 'claimed'] / median[i]:.1f}x the median for this diagnosis")

    key = ["member", "admitted", "claimed"]
    add(live & c[key].notna().all(axis=1) & c.duplicated(key, keep=False),
        "Looks duplicated: same member, admission date and amount")

    routine = ~c["icd3"].str.match(RECURRING)
    visits = c[routine & live].groupby("member")["admitted"].nunique()
    n = c["member"].map(visits)
    add(routine & live & (n >= 4), lambda i: f"Member has {int(n[i])} separate admissions in this data")

    add((c["admitted"] < c["pol_from"]) | (c["admitted"] > c["pol_to"]),
        "Admission date outside the policy period")
    add(c["noted_rank"] == 2, "Source file already notes: Fraud")
    add(c["noted_rank"] == 1, "Source file already notes: Discrepancy")
    add(c["redflag"].fillna("").astype(str).str.strip().str.upper() == "YES", "Hospital is red-flagged")

    c["reasons"] = reasons.str.join("; ")
    c["suspicious"] = c["reasons"].ne("")
    return c
