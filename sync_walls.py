import datetime, os, subprocess
import numpy as np
import pandas as pd
import requests

HOST = ".".join(["www", "deribit", "com"])
BASE = f"https://{HOST}/api/v2/public/"

spot = requests.get(BASE + "get_index_price?index_name=btc_usd").json()["result"]["index_price"]
opt_res = requests.get(BASE + "get_book_summary_by_currency?currency=BTC&kind=option").json()["result"]

rows = []
for item in opt_res:
    parts = item["instrument_name"].split("-")
    if len(parts) != 4:
        continue
    _, exp_str, strike_str, opt_type = parts
    strike = float(strike_str)
    oi = item.get("open_interest", 0) or 0
    iv = item.get("mark_iv", 0) or 0
    exp_dt = datetime.datetime.strptime(exp_str, "%d%b%y").replace(tzinfo=datetime.timezone.utc, hour=8)
    t_years = max((exp_dt - datetime.datetime.now(datetime.timezone.utc)).total_seconds() / (365.0 * 86400), 1e-5)

    if iv > 0 and oi > 0:
        sigma = iv / 100.0
        d1 = (np.log(spot / strike) + 0.5 * sigma**2 * t_years) / (sigma * np.sqrt(t_years))
        gamma = (np.exp(-0.5 * d1**2) / np.sqrt(2 * np.pi)) / (spot * sigma * np.sqrt(t_years))
        gex = gamma * oi * (spot**2) * 0.01 * (1 if opt_type == "C" else -1)
        rows.append({"expiry": exp_dt, "strike": strike, "iv": iv, "gex": gex})

df_opt = pd.DataFrame(rows)
strike_gex = df_opt.groupby("strike")["gex"].sum().reset_index()
near_gex = strike_gex[(strike_gex["strike"] >= spot * 0.75) & (strike_gex["strike"] <= spot * 1.25)]

call_wall = near_gex.loc[near_gex["gex"].idxmax(), "strike"]
put_wall = near_gex.loc[near_gex["gex"].idxmin(), "strike"]

nearest_exp = df_opt["expiry"].min()
front_chain = df_opt[df_opt["expiry"] == nearest_exp].copy()
front_chain["dist"] = (front_chain["strike"] - spot).abs()
atm_iv = front_chain.sort_values("dist").iloc[0]["iv"] / 100.0

daily_move = spot * atm_iv * np.sqrt(1.0 / 365.0)
iv_upper = spot + daily_move
iv_lower = spot - daily_move

today_str = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT000000Z")
csv_path = os.path.expanduser("~/btc_pine_seed/data/BTC_WALLS.csv")

line = f"{today_str},{call_wall:.2f},{put_wall:.2f},{iv_upper:.2f},{iv_lower:.2f},0\n"
existing = []
if os.path.exists(csv_path):
    with open(csv_path, "r") as f:
        existing = [r for r in f.readlines() if not r.startswith(today_str)]
existing.append(line)
with open(csv_path, "w") as f:
    f.writelines(sorted(existing))

repo_dir = os.path.expanduser("~/btc_pine_seed")
subprocess.run(["git", "-C", repo_dir, "add", "."], check=True)
subprocess.run(["git", "-C", repo_dir, "commit", "-m", "Update BTC walls"], check=False)
subprocess.run(["git", "-C", repo_dir, "push", "-u", "origin", "main"], check=True)
print("Synced to GitHub:", line.strip())
