# backend/main.py
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware
from datetime import datetime
from typing import Optional, Dict
from geopy.geocoders import Nominatim
from geopy.location import Location
from timezonefinder import TimezoneFinder
import swisseph as swe
import pytz
import os
import traceback

app = FastAPI(debug=True)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # ajuste em produção: ["https://seu-dominio.com"]
    allow_methods=["*"],
    allow_headers=["*"],
)

class MapaAstralRequest(BaseModel):
    # front envia assim: date="YYYY-MM-DD", time="HH:MM", city="Cidade, UF, País"
    date: str
    time: str
    city: str

SIGNOS = [
    "Áries", "Touro", "Gêmeos", "Câncer", "Leão", "Virgem",
    "Libra", "Escorpião", "Sagitário", "Capricórnio", "Aquário", "Peixes"
]

def grau_para_signo(grau: float) -> str:
    """Converte longitude eclíptica (0..360) para 'Signo GG.mm°'."""
    g = grau % 360.0
    idx = int(g // 30)
    no_signo = g % 30
    return f"{SIGNOS[idx]} {no_signo:.2f}°"

def calcular_posicoes_planetas(jd_ut: float) -> Dict[str, Dict[str, str]]:
    """Posições dos planetas principais em longitude eclíptica tropical."""
    planetas = {
        0: "Sol", 1: "Lua", 2: "Mercúrio", 3: "Vênus", 4: "Marte",
        5: "Júpiter", 6: "Saturno", 7: "Urano", 8: "Netuno", 9: "Plutão"
    }
    out: Dict[str, Dict[str, str]] = {}
    for pid, nome in planetas.items():
        pos, _ = swe.calc_ut(jd_ut, pid)   # (lon, lat, dist, lon_speed, lat_speed, dist_speed)
        lon = float(pos[0]) % 360.0
        out[nome] = {"grau": f"{lon:.2f}°", "signo": grau_para_signo(lon)}
    return out

@app.get("/health")
def health():
    return {"ok": True}

@app.get("/debug/ascmc")
def debug_ascmc(city: str, date: str, time: str):
    """Endpoint de auditoria: retorna ascmc cru e cúspides."""
    try:
        geolocator = Nominatim(user_agent="mapa-astral")
        location: Optional[Location] = geolocator.geocode(city)  # type: ignore[call-overload]
        if location is None:
            raise HTTPException(status_code=404, detail=f"Cidade não encontrada: {city}")

        lat = float(location.latitude); lon = float(location.longitude)
        tz = TimezoneFinder().timezone_at(lng=lon, lat=lat) or "America/Sao_Paulo"
        if "Brazil" in tz or tz.startswith("Etc/"):
            tz = "America/Sao_Paulo"

        dt_local = datetime.strptime(f"{date} {time}", "%Y-%m-%d %H:%M")
        utc_dt = pytz.timezone(tz).localize(dt_local).astimezone(pytz.utc)

        swe.set_ephe_path(os.path.join(os.path.dirname(__file__), "ephe"))
        jd_ut = swe.julday(
            utc_dt.year, utc_dt.month, utc_dt.day,
            utc_dt.hour + utc_dt.minute/60.0 + utc_dt.second/3600.0
        )

        cusps, ascmc = swe.houses(jd_ut, lat, lon, b'P')
        return {
            "ascmc": [float(x) for x in ascmc],
            "cusps_len": len(cusps),
            "cusps_sample": [float(x) for x in (cusps[:4] if len(cusps) >= 4 else cusps)],
            "jd_ut": jd_ut,
            "utc": utc_dt.strftime("%Y-%m-%d %H:%M:%S"),
            "coords": {"lat": lat, "lon": lon},
            "tz": tz,
        }
    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Erro interno: {type(e).__name__}: {e}")

@app.post("/mapa-astral")
def gerar_mapa_astral(req: MapaAstralRequest):
    try:
        # --- Geocodificação
        geolocator = Nominatim(user_agent="mapa-astral")
        location: Optional[Location] = geolocator.geocode(req.city)  # type: ignore[call-overload]
        if location is None:
            raise HTTPException(status_code=404, detail=f"Cidade não encontrada: {req.city}")

        latitude = float(location.latitude)
        longitude = float(location.longitude)

        # --- Timezone
        tf = TimezoneFinder()
        tz = tf.timezone_at(lng=longitude, lat=latitude) or "America/Sao_Paulo"
        # normaliza casos 'Etc/GMT±' e strings com 'Brazil'
        if "Brazil" in tz or tz.startswith("Etc/"):
            tz = "America/Sao_Paulo"

        # --- Local -> UTC
        try:
            dt_local = datetime.strptime(f"{req.date} {req.time}", "%Y-%m-%d %H:%M")
        except ValueError:
            raise HTTPException(status_code=422, detail="Formato inválido. Use date=YYYY-MM-DD e time=HH:MM.")

        local_dt = pytz.timezone(tz).localize(dt_local)
        utc_dt = local_dt.astimezone(pytz.utc)

        # --- Efemérides
        swe.set_ephe_path(os.path.join(os.path.dirname(__file__), "ephe"))

        # --- JD UT
        jd_ut = swe.julday(
            utc_dt.year, utc_dt.month, utc_dt.day,
            utc_dt.hour + utc_dt.minute/60.0 + utc_dt.second/3600.0
        )

        # --- Planetas
        planetas = calcular_posicoes_planetas(jd_ut)

        # --- Casas e ângulos (ordem correta: (cusps, ascmc))
        cusps, ascmc = swe.houses(jd_ut, latitude, longitude, b'P')

        asc = float(ascmc[0])                    # Ascendente
        mc  = float(ascmc[1])                    # Meio do Céu
        dc  = (asc + 180.0) % 360.0              # Descendente
        ic  = (mc  + 180.0) % 360.0              # Fundo do Céu

        # 'cusps' pode vir 13 (dummy em 0; casas 1..12) ou 12 itens (casas 0..11)
        n_cusps = len(cusps)
        casas_dict: Dict[str, str] = {}
        if n_cusps == 13:
            for i in range(1, 13):
                casas_dict[f"Casa {i}"] = f"{(float(cusps[i]) % 360.0):.2f}°"
        elif n_cusps == 12:
            for i in range(12):
                casas_dict[f"Casa {i+1}"] = f"{(float(cusps[i]) % 360.0):.2f}°"
        else:
            casas_dict = {f"Casa {i+1}": "—" for i in range(12)}  # fallback

        pontos = {
            "Ascendente":   {"grau": f"{asc:.2f}°", "signo": grau_para_signo(asc)},
            "Descendente":  {"grau": f"{dc:.2f}°",  "signo": grau_para_signo(dc)},
            "Meio_do_Ceu":  {"grau": f"{mc:.2f}°",  "signo": grau_para_signo(mc)},
            "Fundo_do_Ceu": {"grau": f"{ic:.2f}°",  "signo": grau_para_signo(ic)},
        }

        return {
            "localizacao": {
                "cidade": location.address or req.city,
                "latitude": latitude,
                "longitude": longitude,
                "timezone": tz,
            },
            "data_utc": utc_dt.strftime("%Y-%m-%d %H:%M:%S"),
            "julian_day": jd_ut,
            "planetas": planetas,
            "casas": casas_dict,
            "pontos_importantes": pontos,
        }

    except HTTPException:
        raise
    except Exception as e:
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Erro interno: {type(e).__name__}: {e}")
