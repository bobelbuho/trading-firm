"""
Télécharge les prix journaliers d'environ 70 marchés depuis Yahoo et les range
dans ..\\..\\prix.zip, pour la recherche. Aucun compte, aucun ordre.
Usage: python research/collecter_prix.py
"""

import io
import sys
import time
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8")

MARCHES = {
    "indices": ["^GSPC", "^NDX", "^DJI", "^RUT", "^GDAXI", "^FCHI", "^FTSE", "^STOXX50E", "^N225", "^HSI", "^AXJO",
                "^GSPTSE", "^BVSP", "^BSESN", "^KS11", "^TWII", "^SSMI", "^IBEX", "^AEX", "^VIX", "^VIX3M", "^TNX", "^IRX"],
    "etf": ["SPY", "QQQ", "IWM", "EFA", "EEM", "VGK", "EWJ", "GLD", "SLV", "DBC", "USO", "SHY", "IEF", "TLT", "TIP",
            "LQD", "HYG", "VNQ", "XLK", "XLF", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU", "XLB", "MTUM", "QUAL", "USMV",
            "VLUE", "URTH", "ACWI", "SSO"],
    "pea": ["CW8.PA", "WPEA.PA", "LWLD.PA", "CL2.PA", "ESE.PA"],
    "futures": ["GC=F", "SI=F", "HG=F", "PL=F", "CL=F", "NG=F", "ZC=F", "ZW=F", "ZS=F", "ES=F", "NQ=F", "ZN=F", "ZB=F"],
    "devises": ["EURUSD=X", "GBPUSD=X", "USDJPY=X", "AUDUSD=X", "NZDUSD=X", "USDCAD=X", "USDCHF=X", "EURGBP=X", "EURJPY=X", "EURCHF=X"],
    "crypto": ["BTC-USD", "ETH-USD", "SOL-USD", "BNB-USD", "XRP-USD"],
}
SORTIE = Path(__file__).resolve().parent.parent.parent / "prix.zip"


def telecharger(ticker: str, essais: int = 3):
    import yfinance as yf

    for n in range(essais):
        try:
            df = yf.Ticker(ticker).history(period="max", interval="1d", auto_adjust=False, actions=False)
            if len(df):
                df.index = [t.date() for t in df.index]
                return df
        except Exception as e:
            print(f"  {ticker}: {str(e)[:80]}")
        time.sleep(3 * (n + 1))
    return None


def main() -> None:
    ok, ko = 0, []
    temporaire = SORTIE.with_suffix(".tmp")
    with zipfile.ZipFile(temporaire, "w", zipfile.ZIP_DEFLATED) as z:
        for famille, tickers in MARCHES.items():
            for ticker in tickers:
                df = telecharger(ticker)
                if df is None:
                    ko.append(ticker)
                    if ok == 0 and len(ko) >= 3:
                        raise SystemExit("Yahoo ne répond pas : collecte abandonnée, l'ancien prix.zip est gardé.")
                    continue
                buffer = io.StringIO()
                df.round(6).to_csv(buffer, index_label="Date")
                z.writestr(f"{famille}/{ticker.replace('=', '_').replace('^', '')}.csv", buffer.getvalue())
                ok += 1
                print(f"  {ticker:10s} {len(df)} jours, {df.index[0]} -> {df.index[-1]}", flush=True)
                time.sleep(0.4)
    temporaire.replace(SORTIE)
    from research import garder_iota, resumer_volume_et_hausse      # après l'enregistrement : une panne ici ne perd pas prix.zip
    resume = resumer_volume_et_hausse.resumer()                     # rien tant que l'épreuve n'a pas de verdict
    print(f"\n{ok} marchés enregistrés dans prix.zip" + (f", introuvables : {', '.join(ko)}" if ko else "")
          + f" ; IOTA : {garder_iota.garder()}" + (f" ; résumé de l'épreuve : {resume}" if resume else ""))


if __name__ == "__main__":
    main()
