import query
import re
from datetime import datetime, timedelta

# ======================================================
# 1. ALIAS MAPPING
# ======================================================
ALIAS_MAP = {
    "total_dpk": ["total dpk", "dpk hari ini", "dpk kemarin", "dpk", "berapa total dpk", "cek dpk"],
    "total_balance_product": ["saldo produk", "saldo per produk", "balance produk", "total balance product", "saldo ca sa td", "cek produk"],
    "total_balance_channel": ["saldo channel", "saldo per channel", "balance channel", "digital assisted", "cek channel"],
    "cof_product": ["cof produk", "cof product", "cof ca sa td", "biaya dana produk"],
    "cof_channel": ["cof channel", "cof per channel", "cof digital assisted", "biaya dana channel"],
    "total_cof": ["total cof", "cof keseluruhan", "cof bank", "cek cof"],
    "beban_bunga": ["beban bunga", "biaya bunga", "interest expense", "cek bunga"],
    "movement_dpk": ["movement dpk", "pergerakan dpk", "dpk bergerak", "selisih dpk", "dpk vs"],
    "detail_cif": ["detail cif", "detail cifid", "saldo cif", "cek cif", "cifid"],
    "breakdown_dpk": ["breakdown dpk", "dpk range", "laporan dpk", "dpk harian"]
}

# ======================================================
# 2. PARSE TANGGAL
# ======================================================
def parse_date(text):
    if text is None:
        return None
    text = text.strip().lower()

    if text == "hari ini":
        return datetime.today().strftime("%Y-%m-%d")

    if text == "kemarin":
        return (datetime.today() - timedelta(days=1)).strftime("%Y-%m-%d")

    m = re.search(r"\b\d{4}-\d{2}-\d{2}\b", text)
    if m:
        return m.group(0)
    return None


# PARSE RANGE TANGGAL (sd)
def parse_date_range(text):
    m = re.search(r"(\d{4}-\d{2}-\d{2})\s*(sd|-|to)\s*(\d{4}-\d{2}-\d{2})", text)
    if not m:
        return None, None
    return m.group(1), m.group(3)


# ======================================================
# 3. DETEKSI COMMAND
# ======================================================
def detect_command(user_input):
    for key, aliases in ALIAS_MAP.items():
        for alias in aliases:
            if user_input.startswith(alias):
                return key, alias
    return None, None


# ======================================================
# 4. FUNGSI TAMBAHAN
# ======================================================
def get_total_dpk(date):
    rows = query.fetch_total_dpk_by_date(date)
    if not rows:
        return 0
    return sum([x["total_balance"] for x in rows])


def extract_cif(text):
    m = re.search(r"\b\d{9,16}\b", text)
    return m.group(0) if m else None


def get_detail_cif(cif, date):
    data = query.fetch_total_dpk_by_date(date)
    detail = [x for x in data if str(x.get("CIFID", "")) == str(cif)]
    if not detail:
        return None

    ca = sum(x['total_balance'] for x in detail if x['product_category'] == "CA")
    sa = sum(x['total_balance'] for x in detail if x['product_category'] == "SA")
    td = sum(x['total_balance'] for x in detail if x['product_category'] == "TD")
    total = ca + sa + td

    ca_int = sum(x['total_interest'] for x in detail if x['product_category']=="CA")
    sa_int = sum(x['total_interest'] for x in detail if x['product_category']=="SA")
    td_int = sum(x['total_interest'] for x in detail if x['product_category']=="TD")
    total_int = ca_int + sa_int + td_int

    return {
        "CA": ca, "SA": sa, "TD": td, "TOTAL": total,
        "CA_COF": (ca_int / ca * 100) if ca else 0,
        "SA_COF": (sa_int / sa * 100) if sa else 0,
        "TD_COF": (td_int / td * 100) if td else 0,
        "TOTAL_COF": (total_int / total * 100) if total else 0
    }


# ======================================================
# 5. BREAKDOWN DPK RANGE
# ======================================================
def get_breakdown_dpk(start_date, end_date):
    sd = datetime.strptime(start_date, "%Y-%m-%d")
    ed = datetime.strptime(end_date, "%Y-%m-%d")

    dates = []
    curr = sd
    while curr <= ed:
        dates.append(curr.strftime("%Y-%m-%d"))
        curr += timedelta(days=1)

    results = {
        "dates": dates,
        "total": [],
        "CA": [],
        "SA": [],
        "TD": []
    }

    for d in dates:
        rows = query.fetch_total_dpk_by_date(d)
        total = sum(x["total_balance"] for x in rows)
        ca = sum(x["total_balance"] for x in rows if x["product_category"] == "CA")
        sa = sum(x["total_balance"] for x in rows if x["product_category"] == "SA")
        td = sum(x["total_balance"] for x in rows if x["product_category"] == "TD")

        results["total"].append(total)
        results["CA"].append(ca)
        results["SA"].append(sa)
        results["TD"].append(td)

    return results


# ======================================================
# 6. MAIN PROCESSOR
# ======================================================
def run_query(user_input):
    """
    Unified runner for user_input.
    Replace the previous run_query implementation with this to avoid syntax/indent errors.
    """

    user_input = user_input.strip().lower()
    qtype, alias_text = detect_command(user_input)

    if not qtype:
        return "Perintah tidak dikenali."

    # remove the alias text to get the rest of parameters (dates, codes, etc)
    rest = user_input.replace(alias_text, "").strip()
    date = parse_date(rest)
    if not date:
        date = datetime.today().strftime("%Y-%m-%d")

    try:
        # 1. TOTAL DPK
        if qtype == "total_dpk":
            total = get_total_dpk(date)
            return f"Total DPK {date}: Rp {total:,.0f}"

        # 2. SALDO PRODUK
        elif qtype == "total_balance_product":
            v = query.fetch_balance_per_product(date)
            return f"CA Rp{v['CA']:,.0f}, SA Rp{v['SA']:,.0f}, TD Rp{v['TD']:,.0f}"

        # 3. SALDO CHANNEL
        elif qtype == "total_balance_channel":
            v = query.fetch_balance_per_channel(date)
            return f"Digital Rp{v['Digital']:,.0f}, Assisted Rp{v['Fully Sales Assisted']:,.0f}"

        # 4. COF PRODUK
        elif qtype == "cof_product":
            v = query.fetch_cof_per_product(date)
            return f"CA {v['CA']:.2f}%, SA {v['SA']:.2f}%, TD {v['TD']:.2f}%"

        # 5. COF CHANNEL
        elif qtype == "cof_channel":
            v = query.fetch_cof_per_channel(date)
            return f"Digital {v['Digital']:.2f}%, Assisted {v['Fully Sales Assisted']:.2f}%"

        # 6. TOTAL COF
        elif qtype == "total_cof":
            v = query.fetch_total_cof(date)
            return f"Total COF {date}: {v:.2f}%"

        # 7. BEBAN BUNGA
        elif qtype == "beban_bunga":
            v = query.fetch_beban_bunga(date)
            return f"Beban bunga {date}: Rp {v:,.0f}"

        # 8. MOVEMENT DPK (Total + CA + SA + TD)
        elif qtype == "movement_dpk":
            # parse dates: support "movement dpk 2025-11-20 vs 2025-11-19" or "movement dpk kemarin"
            if "vs" in rest:
                parts = rest.split("vs")
                d1 = parse_date(parts[0].strip())
                d2 = parse_date(parts[1].strip())
            else:
                d1 = date
                d2 = (datetime.strptime(date, "%Y-%m-%d") - timedelta(days=1)).strftime("%Y-%m-%d")

            if not d1 or not d2:
                return "Format salah. Contoh: movement dpk 2025-11-20 vs 2025-11-19"

            # total
            t1 = get_total_dpk(d1)
            t2 = get_total_dpk(d2)
            diff_total = t1 - t2
            pct_total = diff_total / t2 * 100 if t2 else 0
            sign_total = "Naik" if diff_total > 0 else "Turun"

            # per product using existing query function
            prod1 = query.fetch_balance_per_product(d1)
            prod2 = query.fetch_balance_per_product(d2)

            ca1, sa1, td1 = prod1['CA'], prod1['SA'], prod1['TD']
            ca2, sa2, td2 = prod2['CA'], prod2['SA'], prod2['TD']

            diff_ca = ca1 - ca2
            diff_sa = sa1 - sa2
            diff_td = td1 - td2

            pct_ca = diff_ca / ca2 * 100 if ca2 else 0
            pct_sa = diff_sa / sa2 * 100 if sa2 else 0
            pct_td = diff_td / td2 * 100 if td2 else 0

            sign_ca = "Naik" if diff_ca > 0 else "Turun"
            sign_sa = "Naik" if diff_sa > 0 else "Turun"
            sign_td = "Naik" if diff_td > 0 else "Turun"

            # nicely formatted table-like output for easy copy-paste
            out = []
            out.append(f"Movement DPK {d1} vs {d2}")
            out.append("-" * 60)
            out.append(f"{'Item':<10} | {'Date 1':>18} | {'Date 2':>18} | {'Diff':>18} | {'%':>8}")
            out.append("-" * 60)
            out.append(f"{'TOTAL':<10} | {t1:>18,.0f} | {t2:>18,.0f} | {diff_total:>18,.0f} | {pct_total:>7.2f}%")
            out.append(f"{'CA':<10}    | {ca1:>18,.0f} | {ca2:>18,.0f} | {diff_ca:>18,.0f} | {pct_ca:>7.2f}%")
            out.append(f"{'SA':<10}    | {sa1:>18,.0f} | {sa2:>18,.0f} | {diff_sa:>18,.0f} | {pct_sa:>7.2f}%")
            out.append(f"{'TD':<10}    | {td1:>18,.0f} | {td2:>18,.0f} | {diff_td:>18,.0f} | {pct_td:>7.2f}%")

            return "\n".join(out)

        # 9. DETAIL CIF
        elif qtype == "detail_cif":
            cif = extract_cif(rest)
            if not cif:
                return "CIFID tidak ditemukan di input."

            detail = get_detail_cif(cif, date)
            if not detail:
                return f"Tidak ada data untuk CIFID {cif} pada {date}."

            acc_names = [x['AccName'] for x in query.fetch_total_dpk_by_date(date) if str(x["CIFID"]) == str(cif)]
            acc_text = "\n  - ".join(acc_names)

            return (
                f"Detail CIF {cif} ({date}):\n"
                f"AccName:\n  - {acc_text}\n"
                f"CA: Rp {detail['CA']:,.0f}\n"
                f"SA: Rp {detail['SA']:,.0f}\n"
                f"TD: Rp {detail['TD']:,.0f}\n"
                f"Total: Rp {detail['TOTAL']:,.0f}\n"
                f"COF CA: {detail['CA_COF']:.2f}%\n"
                f"COF SA: {detail['SA_COF']:.2f}%\n"
                f"COF TD: {detail['TD_COF']:.2f}%\n"
                f"Total COF: {detail['TOTAL_COF']:.2f}%"
            )

        # 10. BREAKDOWN DPK RANGE (TABLE)
        elif qtype == "breakdown_dpk":
            d1, d2 = parse_date_range(rest)
            if not d1 or not d2:
                return "Format salah. Contoh: breakdown dpk 2025-11-16 sd 2025-11-19"

            data = get_breakdown_dpk(d1, d2)

            # simple ascii table (copy-paste friendly)
            col_width = 20
            table = ""
            # header
            table += "|" + "Tanggal".ljust(col_width) + "|"
            for dt in data["dates"]:
                table += dt.ljust(col_width) + "|"
            table += "\n"
            # sep
            table += "|" + ("-" * col_width) + "|"
            for _ in data["dates"]:
                table += ("-" * col_width) + "|"
            table += "\n"
            # rows
            table += "|" + "Total DPK".ljust(col_width) + "|"
            for x in data["total"]:
                table += f"{x:,.0f}".ljust(col_width) + "|"
            table += "\n"
            table += "|" + "CA".ljust(col_width) + "|"
            for x in data["CA"]:
                table += f"{x:,.0f}".ljust(col_width) + "|"
            table += "\n"
            table += "|" + "SA".ljust(col_width) + "|"
            for x in data["SA"]:
                table += f"{x:,.0f}".ljust(col_width) + "|"
            table += "\n"
            table += "|" + "TD".ljust(col_width) + "|"
            for x in data["TD"]:
                table += f"{x:,.0f}".ljust(col_width) + "|"
            table += "\n"

            return table

        else:
            return "Perintah tidak dikenali."

    except Exception as e:
        return f"Error menjalankan query: {str(e)}"

