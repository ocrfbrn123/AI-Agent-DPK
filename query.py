import pyodbc

# ===============================
# 1. DATABASE CONNECTION
# ===============================
def get_connection():
    return pyodbc.connect(
        'DRIVER={ODBC Driver 18 for SQL Server};'
        'SERVER=10.130.2.167;'
        'DATABASE=VisionMIS;'
        'UID=dwhuser;'
        'PWD=nbdwhuser22;'
        'Encrypt=no;'
    )

# ===============================
# 2. BASE QUERY (dipakai semua)
# ===============================
def fetch_total_dpk_by_date(date_input):
    conn = get_connection()
    cursor = conn.cursor()

    query_sql = f"""
    SELECT 
        CASE 
            WHEN xa.TblSrc IN ('CurrAcc','CurrAccFac','ABPGiro') THEN 'CA'
            WHEN xa.TblSrc IN ('TDep','ABPDeposito') THEN 'TD'
            WHEN xa.TblSrc = 'Saving' THEN 'SA'
        END AS product_category,

        CASE 
            WHEN xb.CustomerType = 'I' THEN 'Retail'
            ELSE 'Non-Retail'
        END AS segment,

        CASE 
            WHEN xa.BranchID = '999' THEN 'Digital'
            ELSE 'Fully Sales Assisted'
        END AS channel_category,

        xa.CIFID,
        xa.AccName,
        SUM(xa.CurrBalance) AS total_balance,
        SUM(xa.CurrBalance * xa.InterestRt) AS total_interest

    FROM VisionMIS.VisionMIS.AccBalance xa
    LEFT JOIN VisionMIS.VisionMIS.Customer xb 
           ON xa.CIFID = xb.CIFID

    WHERE xa.DataDt = '{date_input}'
      AND xa.TblSrc IN ('Saving','CurrAcc','CurrAccFac','ABPGiro','TDep','ABPDeposito')
      AND xa.ProductCode <> '28'
      AND xa.BIAccountStatus = '1'

    GROUP BY 
        CASE 
            WHEN xa.TblSrc IN ('CurrAcc','CurrAccFac','ABPGiro') THEN 'CA'
            WHEN xa.TblSrc IN ('TDep','ABPDeposito') THEN 'TD'
            WHEN xa.TblSrc = 'Saving' THEN 'SA'
        END,
        CASE 
            WHEN xb.CustomerType = 'I' THEN 'Retail'
            ELSE 'Non-Retail'
        END,
        CASE 
            WHEN xa.BranchID = '999' THEN 'Digital'
            ELSE 'Fully Sales Assisted'
        END,
        xa.CIFID,
        xa.AccName
    """

    cursor.execute(query_sql)
    rows = cursor.fetchall()
    columns = [column[0] for column in cursor.description]
    conn.close()

    return [dict(zip(columns, row)) for row in rows]



# ===============================
# 3. ANALIS PER PRODUK / CHANNEL
# ===============================
def fetch_balance_per_product(date_input):
    data = fetch_total_dpk_by_date(date_input)
    return {
        'CA': sum(x['total_balance'] for x in data if x['product_category'] == 'CA'),
        'TD': sum(x['total_balance'] for x in data if x['product_category'] == 'TD'),
        'SA': sum(x['total_balance'] for x in data if x['product_category'] == 'SA')
    }


def fetch_balance_per_channel(date_input):
    data = fetch_total_dpk_by_date(date_input)
    return {
        'Digital': sum(x['total_balance'] for x in data if x['channel_category'] == 'Digital'),
        'Fully Sales Assisted': sum(x['total_balance'] for x in data if x['channel_category'] == 'Fully Sales Assisted')
    }


def fetch_cof_per_product(date_input):
    data = fetch_total_dpk_by_date(date_input)
    output = {}
    for p in ['CA', 'TD', 'SA']:
        bal = sum(x['total_balance'] for x in data if x['product_category'] == p)
        intr = sum(x['total_interest'] for x in data if x['product_category'] == p)
        output[p] = intr / bal * 100 if bal else 0
    return output


def fetch_cof_per_channel(date_input):
    data = fetch_total_dpk_by_date(date_input)
    output = {}
    for c in ['Digital', 'Fully Sales Assisted']:
        bal = sum(x['total_balance'] for x in data if x['channel_category'] == c)
        intr = sum(x['total_interest'] for x in data if x['channel_category'] == c)
        output[c] = intr / bal * 100 if bal else 0
    return output


def fetch_total_cof(date_input):
    data = fetch_total_dpk_by_date(date_input)
    total_bal = sum(x['total_balance'] for x in data)
    total_int = sum(x['total_interest'] for x in data)
    return total_int / total_bal * 100 if total_bal else 0


def fetch_beban_bunga(date_input):
    data = fetch_total_dpk_by_date(date_input)
    return sum(x['total_interest'] for x in data)


# ===============================
# 4. NEW FEATURE — MOVEMENT DPK
# ===============================
def fetch_movement(date1, date2):

    d1 = fetch_total_dpk_by_date(date1)
    d2 = fetch_total_dpk_by_date(date2)

    total1 = sum(x['total_balance'] for x in d1)
    total2 = sum(x['total_balance'] for x in d2)

    diff_total = total1 - total2

    prod1 = fetch_balance_per_product(date1)
    prod2 = fetch_balance_per_product(date2)

    chan1 = fetch_balance_per_channel(date1)
    chan2 = fetch_balance_per_channel(date2)

    cof1 = fetch_total_cof(date1)
    cof2 = fetch_total_cof(date2)

    text = f"""
📊 **Movement DPK {date1} vs {date2}**

• Total DPK:
  - {date1}: Rp {total1:,.0f}
  - {date2}: Rp {total2:,.0f}
  - Movement: Rp {diff_total:,.0f}

• Per Produk:
  CA: {prod1['CA'] - prod2['CA']:,.0f}
  TD: {prod1['TD'] - prod2['TD']:,.0f}
  SA: {prod1['SA'] - prod2['SA']:,.0f}

• Per Channel:
  Digital: {chan1['Digital'] - chan2['Digital']:,.0f}
  Assisted: {chan1['Fully Sales Assisted'] - chan2['Fully Sales Assisted']:,.0f}

• COF:
  - {date1}: {cof1:.2f}%
  - {date2}: {cof2:.2f}%
  - Movement: {(cof1 - cof2):.2f}%
"""

    return text


# ===============================
# 5. NEW FEATURE — CIFID DETAIL
# ===============================
def fetch_cifid_detail(cifid, date_input):

    data = fetch_total_dpk_by_date(date_input)
    data = [x for x in data if str(x['CIFID']) == str(cifid)]

    if not data:
        return f"Tidak ada data CIFID {cifid} pada {date_input}"

    acc_list = [f"{x['AccNo']} - {x.get('AccName','Unknown')} : Rp {x['total_balance']:,.0f}" for x in data]
    acc_text = "\n  - ".join(acc_list)


    total = sum(x['total_balance'] for x in data)
    total_int = sum(x['total_interest'] for x in data)
    total_cof = total_int / total * 100 if total else 0

    prod = {
        "CA": sum(x['total_balance'] for x in data if x['product_category'] == "CA"),
        "TD": sum(x['total_balance'] for x in data if x['product_category'] == "TD"),
        "SA": sum(x['total_balance'] for x in data if x['product_category'] == "SA"),
    }

    cof_prod = {}
    for p in ["CA", "TD", "SA"]:
        bal = sum(x['total_balance'] for x in data if x['product_category'] == p)
        intr = sum(x['total_interest'] for x in data if x['product_category'] == p)
        cof_prod[p] = intr / bal * 100 if bal else 0

    text = f"""
📌 **Detail CIFID {cifid} — {date_input}**

• Rekening / AccName:
  - {acc_text}

• Total DPK: Rp {total:,.0f}
• Total COF: {total_cof:.2f}%

• Balance per produk:
  - CA: Rp {prod['CA']:,.0f}
  - SA: Rp {prod['SA']:,.0f}
  - TD: Rp {prod['TD']:,.0f}

• COF per produk:
  - CA: {cof_prod['CA']:.2f}%
  - SA: {cof_prod['SA']:.2f}%
  - TD: {cof_prod['TD']:.2f}%
"""

    return text

# ===============================
# 6. TIME SERIES DPK (PER TANGGAL)
# ===============================
from datetime import datetime, timedelta

def fetch_timeseries_dpk(start_date, end_date):
    """
    Menghasilkan:
    {
      '2025-11-16': {'TOTAL': xxx, 'CA': xxx, 'SA': xxx, 'TD': xxx},
      '2025-11-17': {...},
      ...
    }
    """

    # generate list tanggal
    d1 = datetime.strptime(start_date, "%Y-%m-%d")
    d2 = datetime.strptime(end_date, "%Y-%m-%d")

    delta = (d2 - d1).days
    tanggal_list = [(d1 + timedelta(days=i)).strftime("%Y-%m-%d") for i in range(delta + 1)]

    output = {}

    for t in tanggal_list:
        data = fetch_total_dpk_by_date(t)

        total = sum(x['total_balance'] for x in data)
        ca = sum(x['total_balance'] for x in data if x['product_category'] == "CA")
        sa = sum(x['total_balance'] for x in data if x['product_category'] == "SA")
        td = sum(x['total_balance'] for x in data if x['product_category'] == "TD")

        output[t] = {
            "TOTAL": total,
            "CA": ca,
            "SA": sa,
            "TD": td,
        }

    return output
