"""One-off: 1991-2020 monthly mean sea surface temperature of the tropical Pacific (20S-20N, 120E-70W, 0.25 deg),
from ten days of each month of NOAA's daily OISST v2.1 (AWS open data, about 6 GB read, nothing kept but the mean).
Writes sst_clim_1991_2020.npz (integers, value/20 = degC; -9999 = land), which refresh.py uses
for the anomaly map. The region means were checked against NOAA CPC's weekly index on 23 Dec 2026: within 0.1 degC
in 8 weeks between Aug 2023 and Dec 2026. Needs netCDF4 and numpy; run: python3 sst_climatology.py"""
import os, time, urllib.request, concurrent.futures as cf
import netCDF4, numpy as np
B="https://noaa-cdr-sea-surface-temp-optimum-interpolation-pds.s3.amazonaws.com/data/v2.1/avhrr/"
def one(a):
    y,m,d=a; u=f"{B}{y}{m:02d}/oisst-avhrr-v02r01.{y}{m:02d}{d:02d}.nc"
    for k in range(4):
        try: b=urllib.request.urlopen(u,timeout=60).read(); break
        except Exception as e:
            if k==3: return a,None
            time.sleep(2)
    ds=netCDF4.Dataset("x",memory=b); v=ds["sst"]; v.set_auto_maskandscale(False)
    s=v[0,0,280:440,480:1160].astype("i2"); s[s==-999]=-32000; ds.close()   # 20S-20N, 120E-70W, 0.25 deg
    return a,s
if __name__=="__main__":
    S=np.zeros((12,160,680));N=np.zeros((12,160,680),int);miss=[];t=time.time()
    J=[(y,m,d) for y in range(1991,2021) for m in range(1,13) for d in range(1,29,3)]
    with cf.ProcessPoolExecutor(12) as ex:
        for i,((y,m,d),s) in enumerate(ex.map(one,J,chunksize=4)):
            if s is None: miss.append((y,m,d)); continue
            ok=s>-9999; S[m-1][ok]+=s[ok]/100.; N[m-1][ok]+=1
            if i%200==0: print(i,round(time.time()-t),flush=True)
    c = np.where(N >= 150, S / np.maximum(N, 1), np.nan)
    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sst_clim_1991_2020.npz")
    np.savez_compressed(out, c=np.where(np.isfinite(c), np.round(c * 20), -9999).astype("i2")); print("missing days:", miss)
