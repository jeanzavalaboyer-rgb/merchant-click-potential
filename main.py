from __future__ import annotations

from typing import Dict, List, Any, Optional

import pandas as pd
from google.oauth2 import service_account
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError


# =========================
# CONFIG
# =========================
SCOPES = [
    "https://www.googleapis.com/auth/content",
    "https://www.googleapis.com/auth/spreadsheets",
]
SERVICE_ACCOUNT_JSON = "merchantapi-fdx.json"
PAGE_SIZE = 1000

# Google Sheet target
SPREADSHEET_ID = "1I85fT70nVLBTpP-8dUTEIvaXsIX_X93OIx1oKZ1_-vM"
SHEET_NAME = "Click_Potential"

# =========================
# COUNTRY -> MERCHANT ID
# =========================
COUNTRY_ACCOUNTS: Dict[str, str] = {
    "US": "7827",
    "US Outlet": "5299993833",
    "CA": "8302087",
    "JP": "7891802",
    "UK": "118544631",
    "UK Outlet": "108270171",
    "NL": "124464236",
    "DE": "116909869",
    "IT": "5330532502",
    "FR": "117708569",
    "BR": "7591307",
    "CH": "121808172",
    "IN": "104838389",
    "AU": "7935747",
    "MY": "126325112",
    "ES": "136401181",
    "SE": "138809355",
    "SG": "126326167",
    "NZ": "5052884556",
}

# =========================
# AUTH
# =========================
credentials = service_account.Credentials.from_service_account_file(
    SERVICE_ACCOUNT_JSON,
    scopes=SCOPES,
)

content_service = build("content", "v2.1", credentials=credentials)
sheets_service = build("sheets", "v4", credentials=credentials)

# =========================
# QUERY
# =========================
QUERY = (
    "SELECT "
    "  product_view.id, "
    "  product_view.offer_id, "
    "  product_view.language_code, "
    "  product_view.click_potential, "
    "  product_view.click_potential_rank "
    "FROM ProductView"
)


def fetch_country(country_label: str, merchant_id: str) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    page_token: Optional[str] = None

    print(f"\n🔎 Processing {country_label}")

    while True:
        body: Dict[str, Any] = {"query": QUERY, "pageSize": PAGE_SIZE}
        if page_token:
            body["pageToken"] = page_token

        try:
            resp = content_service.reports().search(
                merchantId=merchant_id,
                body=body
            ).execute()
        except HttpError as e:
            print(f"❌ Error in {country_label}: {e}")
            break

        for r in resp.get("results", []):
            pv = r.get("productView", {})
            rows.append({
                "offerId": str(pv.get("offerId") or "").strip(),
                "country": country_label,
                "languageCode": pv.get("languageCode") or "",
                "clickPotential": pv.get("clickPotential") or "",
                "clickPotentialRank": pv.get("clickPotentialRank") or "",
            })

        page_token = resp.get("nextPageToken")
        if not page_token:
            break

    return rows


def overwrite_sheet(df: pd.DataFrame) -> None:
    """
    Clears the tab and writes df starting at A1 (includes headers).
    """
    # Ensure exact column names + order
    df = df[["offerId", "country", "languageCode", "clickPotential", "clickPotentialRank"]]

    values = [df.columns.tolist()] + df.astype(str).fillna("").values.tolist()

    # 1) Clear existing content
    sheets_service.spreadsheets().values().clear(
        spreadsheetId=SPREADSHEET_ID,
        range=f"{SHEET_NAME}!A:Z",
        body={}
    ).execute()

    # 2) Write new content
    sheets_service.spreadsheets().values().update(
        spreadsheetId=SPREADSHEET_ID,
        range=f"{SHEET_NAME}!A1",
        valueInputOption="RAW",
        body={"values": values}
    ).execute()

    print(f"✅ Sheet updated: {SPREADSHEET_ID} / tab: {SHEET_NAME}")


def main():
    all_rows: List[Dict[str, Any]] = []

    for country_label, merchant_id in COUNTRY_ACCOUNTS.items():
        all_rows.extend(fetch_country(country_label, merchant_id))

    print(f"\n✅ Total rows consolidated: {len(all_rows)}")

    if not all_rows:
        print("⚠️ No data found.")
        return

    df = pd.DataFrame(all_rows)

    # Optional sorting (remove if you want raw order)
    df.sort_values(
        by=["country", "clickPotential", "clickPotentialRank", "offerId"],
        inplace=True,
        kind="stable"
    )

    overwrite_sheet(df)


if __name__ == "__main__":
    main()
