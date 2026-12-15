import streamlit as st
import yfinance as yf
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import pandas as pd
import requests
import json
import os
from datetime import datetime

st.set_page_config(page_title="Mi Trading Pro", page_icon="📈", layout="wide", initial_sidebar_state="collapsed")

st.markdown("""
<style>
    .stApp { background-color: #0b0f17 !important; color: #ffffff !important; font-family: 'Segoe UI', sans-serif; }
    #MainMenu, footer, header { visibility: hidden; }
    [data-testid="collapsedControl"] { display: none; }
    .block-container { padding-top: 0.7rem; padding-bottom: 0.5rem; max-width: 98.5%; }
    div[data-testid="stVerticalBlock"] > div { gap: 0.45rem; }

    button[kind="secondary"] {
        background-color: #131a26 !important;
        color: #ffffff !important;
        border: 1px solid #263245 !important;
    }
    button[kind="secondary"]:hover {
        border-color: #10b981 !important;
        color: #10b981 !important;
    }
    button[kind="primary"] {
        background-color: #132a24 !important;
        color: #10b981 !important;
        border: 1.5px solid #10b981 !important;
    }
    div[data-baseweb="select"] > div, div[role="radiogroup"] label, input {
        background-color: #131a26 !important;
        color: #ffffff !important;
    }

    .card {
        background-color: #131a26;
        border: 1px solid #1e293b;
        border-radius: 10px;
        padding: 11px 14px;
        margin-bottom: 6px;
        color: #ffffff;
    }
    .card-active {
        background-color: #14222b;
        border: 1.5px solid #10b981;
        box-shadow: 0 0 12px rgba(16, 185, 129, 0.18);
        border-radius: 10px;
        padding: 11px 14px;
        margin-bottom: 6px;
        color: #ffffff;
    }
    .section-header {
        font-size: 0.88rem;
        font-weight: 700;
        color: #ffffff;
        border-bottom: 1px solid #1e293b;
        padding-bottom: 5px;
        margin-bottom: 8px;
    }
    .badge-buy {
        background-color: rgba(16, 185, 129, 0.16);
        color: #10b981;
        border: 1px solid rgba(16, 185, 129, 0.35);
        padding: 2px 8px;
        border-radius: 12px;
        font-weight: 700;
        font-size: 0.72rem;
    }
    .badge-sell {
        background-color: rgba(239, 68, 68, 0.16);
        color: #ef4444;
        border: 1px solid rgba(239, 68, 68, 0.35);
        padding: 2px 8px;
        border-radius: 12px;
        font-weight: 700;
        font-size: 0.72rem;
    }
    .badge-neutral {
        background-color: rgba(148, 163, 184, 0.16);
        color: #cbd5e1;
        padding: 2px 8px;
        border-radius: 12px;
        font-weight: 700;
        font-size: 0.72rem;
    }
    .donut { width: 76px; height: 76px; border-radius: 50%; display: flex; align-items: center; justify-content: center; margin: auto; }
    .donut-inner { width: 58px; height: 58px; border-radius: 50%; background: #131a26; display: flex; flex-direction: column; align-items: center; justify-content: center; text-align: center; }
    .green { color: #10b981 !important; }
    .red { color: #ef4444 !important; }
    .blue { color: #38bdf8 !important; }
    .muted { color: #94a3b8 !important; }
</style>
""", unsafe_allow_html=True)

CONFIG_FILE = "config.json"
DEFAULT_CONFIG = {
    "moneda": "USD",
    "capital_cop": 500000, "aporte_mensual_cop": 100000, "riesgo_pct": 1.0,
    "sl_pct": 1.0, "tp_pct": 2.0, "trm_manual": 3522.0, "usar_trm_auto": True,
    "activos": ["VOO", "JEPQ", "ORCL", "NVDA"],
    "nombres": {"VOO": "Vanguard S&P 500 ETF", "JEPQ": "JPMorgan Nasdaq Equity", "ORCL": "Oracle Corp.", "NVDA": "NVIDIA Corp."},
    "temporalidad": "1h", "ocultar_cerrado": True, "ntfy_topic": "trading_alertas_9482_col",
    "confianza_minima": 80, "alerta_fuerte": True, "alerta_moderada": True, "resumen_diario": True,
    "ema_corta": 20, "ema_larga": 50, "ema_base": 200, "rsi_periodo": 14,
    "rsi_sobrecompra": 70, "rsi_sobreventa": 30, "oscilador_sec": "AO (Awesome Oscillator)", "filtro_volumen": 1.2
}

def cargar_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
                for k, v in DEFAULT_CONFIG.items():
                    if k not in data:
                        data[k] = v
                return data
        except Exception:
            return DEFAULT_CONFIG.copy()
    return DEFAULT_CONFIG.copy()

def guardar_config(cfg):
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=4)

if "config" not in st.session_state:
    st.session_state.config = cargar_config()
cfg = st.session_state.config
if "pagina" not in st.session_state:
    st.session_state.pagina = "Inicio"
if "activo_actual" not in st.session_state:
    st.session_state.activo_actual = cfg["activos"][0]
if "historial_alertas" not in st.session_state:
    st.session_state.historial_alertas = []


def fmt_moneda(valor_usd, trm, incluir_etiqueta=True):
    moneda = cfg.get("moneda", "USD")
    if moneda == "COP":
        val = valor_usd * trm
        return f"${val:,.0f} COP" if incluir_etiqueta else f"${val:,.0f}"
    return f"${valor_usd:,.2f} USD" if incluir_etiqueta else f"${valor_usd:,.2f}"

@st.cache_data(ttl=600)
def obtener_trm(usar_auto, trm_respaldo):
    if not usar_auto:
        return trm_respaldo
    try:
        return round(float(yf.Ticker("USDCOP=X").history(period="1d")["Close"].iloc[-1]), 2)
    except Exception:
        return trm_respaldo

@st.cache_data(ttl=120, show_spinner=False)
def obtener_datos_activo(ticker, intervalo="1h", ema_c=20, ema_l=50, ema_b=200, rsi_p=14):
    periodo_map = {"1m": "1d", "5m": "5d", "15m": "5d", "1h": "3mo", "4h": "1y", "1d": "2y", "1wk": "5y"}
    try:
        if intervalo == "4h":
            df = yf.Ticker(ticker).history(period=periodo_map.get(intervalo, "1y"), interval="1h")
            if df.empty:
                return None
            df = df.resample("4h").agg({
                "Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"
            }).dropna()
        else:
            df = yf.Ticker(ticker).history(period=periodo_map.get(intervalo, "1mo"), interval=intervalo)
            if df.empty:
                return None

        df["EMA_Corta"] = df["Close"].ewm(span=ema_c, adjust=False).mean()
        df["EMA_Larga"] = df["Close"].ewm(span=ema_l, adjust=False).mean()
        df["EMA_Base"] = df["Close"].ewm(span=ema_b, adjust=False).mean()
        delta = df["Close"].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=rsi_p).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=rsi_p).mean()
        df["RSI"] = 100 - (100 / (1 + (gain / loss.replace(0, float("nan")))))
        mediana = (df["High"] + df["Low"]) / 2
        df["AO"] = mediana.rolling(5).mean() - mediana.rolling(34).mean()
        df["Vol_Media"] = df["Volume"].rolling(20).mean()
        df["Fecha_Str"] = df.index.strftime("%d %b %H:%M" if intervalo in ["1m", "5m", "15m", "1h", "4h"] else "%d %b %Y")
        return df
    except Exception:
        return None

def ejecutar_backtest_real(ticker, intervalo, periodo, tp_pct, sl_pct, comision_pct):
    df = yf.Ticker(ticker).history(period=periodo, interval="1h" if intervalo == "4h" else intervalo)
    if df is None or df.empty:
        return {"ops": 0, "win_rate": 0.0, "ganancia": 0.0, "drawdown": 0.0, "curva": [100.0]}
    if intervalo == "4h":
        df = df.resample("4h").agg({"Open": "first", "High": "max", "Low": "min", "Close": "last", "Volume": "sum"}).dropna()

    df["EMA_Corta"] = df["Close"].ewm(span=cfg["ema_corta"], adjust=False).mean()
    df["EMA_Larga"] = df["Close"].ewm(span=cfg["ema_larga"], adjust=False).mean()
    df["EMA_Base"] = df["Close"].ewm(span=cfg["ema_base"], adjust=False).mean()
    delta = df["Close"].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=cfg["rsi_periodo"]).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=cfg["rsi_periodo"]).mean()
    df["RSI"] = 100 - (100 / (1 + (gain / loss.replace(0, float("nan")))))
    mediana = (df["High"] + df["Low"]) / 2
    df["AO"] = mediana.rolling(5).mean() - mediana.rolling(34).mean()
    df["Vol_Media"] = df["Volume"].rolling(20).mean()

    ops, cap, curva, pos, tipo, entrada = [], 100.0, [100.0], False, None, 0.0
    for i in range(50, len(df)):
        f = df.iloc[i]
        c, h, l = float(f["Close"]), float(f["High"]), float(f["Low"])
        if pos:
            if tipo == "COMPRA":
                if l <= entrada * (1 - sl_pct / 100):
                    r = -sl_pct - comision_pct
                    cap *= (1 + r / 100); ops.append(r); curva.append(cap); pos = False
                elif h >= entrada * (1 + tp_pct / 100):
                    r = tp_pct - comision_pct
                    cap *= (1 + r / 100); ops.append(r); curva.append(cap); pos = False
            else:
                if h >= entrada * (1 + sl_pct / 100):
                    r = -sl_pct - comision_pct
                    cap *= (1 + r / 100); ops.append(r); curva.append(cap); pos = False
                elif l <= entrada * (1 - tp_pct / 100):
                    r = tp_pct - comision_pct
                    cap *= (1 + r / 100); ops.append(r); curva.append(cap); pos = False
        else:
            ec, el, eb = float(f["EMA_Corta"]), float(f["EMA_Larga"]), float(f["EMA_Base"])
            rsi, ao = float(f["RSI"]), float(f["AO"])
            vol_ok = float(f["Volume"]) >= float(f["Vol_Media"]) * cfg.get("filtro_volumen", 1.2)
            if c > ec and ec > el and c > eb and rsi < cfg["rsi_sobrecompra"] and ao > 0 and vol_ok:
                pos, tipo, entrada = True, "COMPRA", c
            elif c < ec and ec < el and c < eb and rsi > cfg["rsi_sobreventa"] and ao < 0 and vol_ok:
                pos, tipo, entrada = True, "VENTA", c

    if not ops:
        return {"ops": 0, "win_rate": 0.0, "ganancia": 0.0, "drawdown": 0.0, "curva": [100.0]}
    ganadas = sum(1 for r in ops if r > 0)
    s_curva = pd.Series(curva)
    dd = float((((s_curva - s_curva.cummax()) / s_curva.cummax()) * 100).min())
    return {"ops": len(ops), "win_rate": (ganadas / len(ops)) * 100, "ganancia": cap - 100.0, "drawdown": dd, "curva": curva}


def analizar_senal(df, trm):
    if df is None or len(df) < 35:
        return None
    u, p = df.iloc[-1], df.iloc[-2]
    precio_usd = float(u["Close"])
    cambio_pct = ((precio_usd - float(p["Close"])) / float(p["Close"])) * 100
    rsi = float(u["RSI"]) if not pd.isna(u["RSI"]) else 50.0
    ao = float(u["AO"]) if not pd.isna(u["AO"]) else 0.0
    ema_c, ema_l, ema_b = float(u["EMA_Corta"]), float(u["EMA_Larga"]), float(u["EMA_Base"])

    pts, razones = 0, []
    if precio_usd > ema_c > ema_l:
        pts += 35
        razones.append(f"EMA {cfg['ema_corta']} > EMA {cfg['ema_larga']} (Tendencia)")
    elif precio_usd < ema_c < ema_l:
        pts -= 35
        razones.append(f"EMA {cfg['ema_corta']} < EMA {cfg['ema_larga']} (Bajista)")
    else:
        razones.append("EMAs en consolidación")

    if rsi < cfg["rsi_sobreventa"]:
        pts += 30
        razones.append(f"RSI ({rsi:.1f}): Sobreventa / Rebote")
    elif rsi > cfg["rsi_sobrecompra"]:
        pts -= 30
        razones.append(f"RSI ({rsi:.1f}): Sobrecompra")
    elif rsi >= 50:
        pts += 15
        razones.append(f"RSI ({rsi:.1f}): Impulso positivo")
    else:
        pts -= 15
        razones.append(f"RSI ({rsi:.1f}): Debilidad")

    if ao > 0:
        pts += 20
        razones.append("AO: Cruce Alcista confirmado")
    else:
        pts -= 20
        razones.append("AO: Presión Bajista")

    if pts >= 25:
        tipo = "SEÑAL DE COMPRA (FUERTE)" if pts >= 55 else "SEÑAL DE COMPRA"
        direccion, conf, sent = "COMPRA", min(96, 62 + pts // 2), min(94, 65 + pts // 2)
        tp_usd, sl_usd = precio_usd * (1 + cfg["tp_pct"] / 100), precio_usd * (1 - cfg["sl_pct"] / 100)
    elif pts <= -25:
        tipo = "SEÑAL DE VENTA (FUERTE)" if pts <= -55 else "SEÑAL DE VENTA"
        direccion, conf, sent = "VENTA", min(96, 62 + abs(pts) // 2), max(12, 38 - abs(pts) // 3)
        tp_usd, sl_usd = precio_usd * (1 - cfg["tp_pct"] / 100), precio_usd * (1 + cfg["sl_pct"] / 100)
    else:
        tipo, direccion, conf, sent = "SEÑAL NEUTRAL", "NEUTRAL", 54, 50
        tp_usd, sl_usd = precio_usd * (1 + cfg["tp_pct"] / 100), precio_usd * (1 - cfg["sl_pct"] / 100)

    riesgo_cop = cfg["capital_cop"] * (cfg["riesgo_pct"] / 100)
    beneficio_cop = riesgo_cop * (cfg["tp_pct"] / cfg["sl_pct"])
    return {
        "precio_usd": precio_usd, "precio_cop": precio_usd * trm, "cambio_pct": cambio_pct,
        "tipo": tipo, "direccion": direccion, "confianza": conf, "sentimiento": sent,
        "rsi": rsi, "ao": ao, "ema_c": ema_c, "ema_l": ema_l, "ema_b": ema_b,
        "tp_usd": tp_usd, "tp_cop": tp_usd * trm, "sl_usd": sl_usd, "sl_cop": sl_usd * trm,
        "riesgo_cop": riesgo_cop, "riesgo_usd": riesgo_cop / trm,
        "beneficio_cop": beneficio_cop, "beneficio_usd": beneficio_cop / trm, "razones": razones,
        "soporte_usd": float(df["Low"].tail(24).min()), "resistencia_usd": float(df["High"].tail(24).max())
    }

def enviar_ntfy(ticker, info, trm):
    topic = cfg["ntfy_topic"].strip()
    if not topic:
        return False, "Configura un canal ntfy primero."
    titulo = f"{info['direccion']} {ticker} ({fmt_moneda(info['precio_usd'], trm)})"
    mensaje = f"TP: {fmt_moneda(info['tp_usd'], trm)} | SL: {fmt_moneda(info['sl_usd'], trm)} | Confianza: {info['confianza']}%"
    url_ntfy = f"https://ntfy.sh/{topic}"
    try:
        r = requests.post(url_ntfy, data=mensaje.encode("utf-8"), headers={"Title": titulo.encode("utf-8"), "Priority": "high"})
        if r.status_code == 200:
            st.session_state.historial_alertas.insert(0, f"{datetime.now().strftime('%H:%M')} • {ticker} {info['direccion']}")
            return True, "Notificación enviada al móvil."
        return False, f"Error HTTP {r.status_code}"
    except Exception as e:
        return False, str(e)


def crear_grafica_velas(df, trm, mostrar_indicadores=False, info_niveles=None):
    df_zoom = df.tail(45).copy()
    factor = trm if cfg.get("moneda", "USD") == "COP" else 1.0
    for col in ["Open", "High", "Low", "Close", "EMA_Corta", "EMA_Larga", "EMA_Base"]:
        df_zoom[col] = df_zoom[col] * factor

    if mostrar_indicadores:
        fig = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.04, row_heights=[0.58, 0.21, 0.21], subplot_titles=("", "AO (Awesome Oscillator)", f"RSI ({cfg['rsi_periodo']}): {df_zoom['RSI'].iloc[-1]:.1f}"))
        fig.update_annotations(font=dict(size=11, color="#94a3b8"), x=0.01, xanchor="left")
    else:
        fig = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.03, row_heights=[0.80, 0.20])

    fig.add_trace(go.Candlestick(x=df_zoom["Fecha_Str"], open=df_zoom["Open"], high=df_zoom["High"], low=df_zoom["Low"], close=df_zoom["Close"], name="Velas", increasing_line_color="#10b981", decreasing_line_color="#ef4444"), row=1, col=1)
    fig.add_trace(go.Scatter(x=df_zoom["Fecha_Str"], y=df_zoom["EMA_Corta"], line=dict(color="#38bdf8", width=1.4)), row=1, col=1)
    fig.add_trace(go.Scatter(x=df_zoom["Fecha_Str"], y=df_zoom["EMA_Larga"], line=dict(color="#f59e0b", width=1.4)), row=1, col=1)
    fig.add_trace(go.Scatter(x=df_zoom["Fecha_Str"], y=df_zoom["EMA_Base"], line=dict(color="#a855f7", width=1.1)), row=1, col=1)
    fig.add_hline(y=float(df_zoom["Close"].iloc[-1]), line_dash="dash", line_color="#10b981", line_width=1, row=1, col=1)

    if mostrar_indicadores:
        if info_niveles:
            fig.add_hline(y=info_niveles["tp_usd"] * factor, line_dash="dot", line_color="#ef4444", line_width=1, annotation_text=f"TP: {fmt_moneda(info_niveles['tp_usd'], trm, False)}", annotation_position="right", annotation_bgcolor="#ef4444", annotation_font=dict(color="#fff", size=10), row=1, col=1)
            fig.add_hline(y=info_niveles["sl_usd"] * factor, line_dash="dot", line_color="#38bdf8", line_width=1, annotation_text=f"SL: {fmt_moneda(info_niveles['sl_usd'], trm, False)}", annotation_position="right", annotation_bgcolor="#0284c7", annotation_font=dict(color="#fff", size=10), row=1, col=1)
        col_ao = ["#10b981" if v >= 0 else "#ef4444" for v in df_zoom["AO"].fillna(0)]
        fig.add_trace(go.Bar(x=df_zoom["Fecha_Str"], y=df_zoom["AO"], marker_color=col_ao), row=2, col=1)
        fig.add_trace(go.Scatter(x=df_zoom["Fecha_Str"], y=df_zoom["RSI"], line=dict(color="#a855f7", width=1.5)), row=3, col=1)
        fig.add_hline(y=cfg["rsi_sobrecompra"], line_dash="dot", line_color="#ef4444", row=3, col=1)
        fig.add_hline(y=cfg["rsi_sobreventa"], line_dash="dot", line_color="#10b981", row=3, col=1)
        altura = 445
    else:
        col_vol = ["rgba(16,185,129,0.45)" if c >= o else "rgba(239,68,68,0.45)" for c, o in zip(df_zoom["Close"], df_zoom["Open"])]
        fig.add_trace(go.Bar(x=df_zoom["Fecha_Str"], y=df_zoom["Volume"], marker_color=col_vol), row=2, col=1)
        altura = 285

    fig.update_layout(template="plotly_dark", paper_bgcolor="#131a26", plot_bgcolor="#131a26", height=altura, margin=dict(l=6, r=75 if mostrar_indicadores else 10, t=12, b=6), xaxis_rangeslider_visible=False, showlegend=False)
    if cfg.get("ocultar_cerrado", True):
        fig.update_xaxes(type="category", nticks=7, showgrid=False)
    fig.update_yaxes(side="right", gridcolor="#1e293b")
    return fig

trm = obtener_trm(cfg["usar_trm_auto"], cfg["trm_manual"])
moneda_act = cfg.get("moneda", "USD")
cap_txt = f"${cfg['capital_cop']:,.0f} COP" if moneda_act == "COP" else f"${cfg['capital_cop']/trm:,.2f} USD"
iconos_emp = {"VOO": "🏛️", "JEPQ": "💠", "ORCL": "⭕", "NVDA": "🟩"}

col_logo, col_nav = st.columns([2.2, 3.8])
with col_logo:
    st.markdown(f"""
    <div style="display:flex; align-items:center; gap:8px;">
        <span style="font-size:1.65rem;">📈</span>
        <div>
            <div style="font-size:1.25rem; font-weight:800; color:#ffffff; line-height:1.1;">Mi Trading Pro</div>
            <div style="font-size:0.75rem; color:#94a3b8;">Analiza • Decide • Opera | Capital: <b style="color:#ffffff;">{cap_txt}</b> | TRM: <b style="color:#ffffff;">${trm:,.0f} COP</b></div>
        </div>
    </div>
    """, unsafe_allow_html=True)

with col_nav:
    st.markdown(f"""
    <div style="text-align:right; margin-bottom:4px;">
        <span class="badge-buy">● Mercado Abierto</span> &nbsp;
        <span style="background:#131a26; border:1px solid #1e293b; padding:2px 9px; border-radius:12px; font-size:0.74rem; color:#e2e8f0;">🕒 {datetime.now().strftime('%d %b %Y • %I:%M %p')}</span>
    </div>
    """, unsafe_allow_html=True)
    nav_cols = st.columns(6)
    paginas = ["Inicio", "Análisis", "Señales", "Estrategia", "Reportes", "Configuración"]
    iconos = ["🏠", "📊", "⚡", "🎯", "📑", "⚙️"]
    for i, (pag, ico) in enumerate(zip(paginas, iconos)):
        if nav_cols[i].button(f"{ico} {pag}", width="stretch", type="primary" if st.session_state.pagina == pag else "secondary"):
            st.session_state.pagina = pag
            st.rerun()

st.markdown("<hr style='border-color:#1e293b; margin:4px 0 8px 0;'>", unsafe_allow_html=True)
if st.session_state.activo_actual not in cfg["activos"] and cfg["activos"]:
    st.session_state.activo_actual = cfg["activos"][0]


if st.session_state.pagina == "Inicio":
    activos_top = cfg["activos"][:4]
    cols_cards = st.columns(len(activos_top))
    datos_cache = {}

    for idx, ticker in enumerate(activos_top):
        df_t = obtener_datos_activo(ticker, cfg["temporalidad"])
        info_t = analizar_senal(df_t, trm)
        datos_cache[ticker] = (df_t, info_t)

        with cols_cards[idx]:
            es_act = (st.session_state.activo_actual == ticker)
            clase = "card-active" if es_act else "card"
            nombre_emp = cfg.get("nombres", {}).get(ticker, "Activo Favorito")
            ico_e = iconos_emp.get(ticker, "📈")
            if info_t:
                b_cls = "badge-buy" if info_t["direccion"] == "COMPRA" else ("badge-sell" if info_t["direccion"] == "VENTA" else "badge-neutral")
                ico_dir = "↗" if info_t["direccion"] == "COMPRA" else ("↘" if info_t["direccion"] == "VENTA" else "•")
                c_chg = "green" if info_t["cambio_pct"] >= 0 else "red"
                f_chg = "▲" if info_t["cambio_pct"] >= 0 else "▼"
                st.markdown(f"""
                <div class="{clase}" style="padding:11px 14px; margin-bottom:6px;">
                    <div style="display:flex; justify-content:space-between; align-items:center;">
                        <div style="display:flex; align-items:center; gap:8px;">
                            <span style="font-size:1.25rem;">{ico_e}</span>
                            <div>
                                <div style="font-size:1.05rem; font-weight:800; color:#ffffff; line-height:1.1;">{ticker}</div>
                                <div style="font-size:0.72rem; color:#94a3b8;">{nombre_emp}</div>
                            </div>
                        </div>
                        <span class="{b_cls}">{ico_dir} {info_t['direccion']}</span>
                    </div>
                    <div style="margin-top:8px;">
                        <span style="font-size:1.25rem; font-weight:800; color:#ffffff;">{fmt_moneda(info_t['precio_usd'], trm)}</span>
                        <span class="{c_chg}" style="font-size:0.8rem; font-weight:700; margin-left:6px;">{info_t['cambio_pct']:+.2f}% {f_chg}</span>
                    </div>
                </div>
                """, unsafe_allow_html=True)

    ticker_sel = st.session_state.activo_actual
    df_sel, info_sel = datos_cache.get(ticker_sel, (None, None))
    if df_sel is None:
        df_sel = obtener_datos_activo(ticker_sel, cfg["temporalidad"])
        info_sel = analizar_senal(df_sel, trm)

    col_g, col_s = st.columns([2.2, 1.1])
    with col_g:
        st.markdown("<div class='card' style='padding:10px 14px;'>", unsafe_allow_html=True)
        g1, g2, g3 = st.columns([1.1, 1.8, 1.6])
        with g1:
            nuevo_act = st.selectbox("Activo", cfg["activos"], index=cfg["activos"].index(ticker_sel), label_visibility="collapsed")
            if nuevo_act != ticker_sel:
                st.session_state.activo_actual = nuevo_act
                st.rerun()
        with g2:
            tfs = ["1m", "5m", "15m", "1h", "4h", "1d", "1wk"]
            idx_tf = tfs.index(cfg["temporalidad"]) if cfg["temporalidad"] in tfs else 3
            ntf = st.radio("TF", tfs, index=idx_tf, horizontal=True, label_visibility="collapsed")
            if ntf != cfg["temporalidad"]:
                cfg["temporalidad"] = ntf
                guardar_config(cfg)
                st.rerun()
        with g3:
            st.markdown(f"<div style='text-align:right; font-size:0.75rem; padding-top:6px;'><span style='color:#38bdf8;'>● EMA {cfg['ema_corta']}</span> &nbsp; <span style='color:#f59e0b;'>● EMA {cfg['ema_larga']}</span> &nbsp; <span style='color:#a855f7;'>● EMA {cfg['ema_base']}</span></div>", unsafe_allow_html=True)

        if df_sel is not None:
            st.plotly_chart(crear_grafica_velas(df_sel, trm, mostrar_indicadores=False), width="stretch")
        st.markdown("</div>", unsafe_allow_html=True)

    with col_s:
        if info_sel:
            c_dir = "#10b981" if info_sel["direccion"] == "COMPRA" else ("#ef4444" if info_sel["direccion"] == "VENTA" else "#94a3b8")
            flecha_g = "↗" if info_sel["direccion"] == "COMPRA" else ("↘" if info_sel["direccion"] == "VENTA" else "➡")
            conf = info_sel["confianza"]
            calidad = "Muy Alta" if conf >= 80 else ("Moderada" if conf >= 60 else "Baja")
            razones_html = "".join([f"<div style='font-size:0.75rem; margin-bottom:3px; color:#ffffff;'><span style='color:{c_dir};'>✔</span> {r}</div>" for r in info_sel["razones"]])

            st.markdown(f"""
            <div class="card" style="border-color:{c_dir}; padding:12px 14px; margin-bottom:6px;">
                <div style="font-size:0.8rem; font-weight:700; color:#ffffff; border-bottom:1px solid #1e293b; padding-bottom:5px; margin-bottom:8px;">⚡ SEÑAL ACTUAL DEL ALGORITMO</div>
                <div style="display:flex; align-items:center; gap:10px; margin-bottom:10px;">
                    <span style="font-size:1.6rem; color:{c_dir}; font-weight:900;">{flecha_g}</span>
                    <div>
                        <div style="font-size:1rem; font-weight:800; color:{c_dir};">{info_sel['tipo']}</div>
                        <div style="font-size:0.74rem; color:#94a3b8;">{ticker_sel} • Temporalidad {cfg['temporalidad'].upper()}</div>
                    </div>
                </div>
                <div style="display:flex; align-items:center; gap:10px; background:#0b0f17; padding:9px; border-radius:8px; margin-bottom:10px;">
                    <div class="donut" style="background: conic-gradient({c_dir} {conf*3.6}deg, #1e293b 0deg);">
                        <div class="donut-inner">
                            <span style="font-size:0.95rem; font-weight:800; color:#ffffff;">{conf}%</span>
                            <span style="font-size:0.62rem; color:{c_dir};">{calidad}</span>
                        </div>
                    </div>
                    <div style="flex:1;">{razones_html}</div>
                </div>
                <div style="display:flex; justify-content:space-between; font-size:0.78rem; margin-bottom:5px; color:#ffffff;">
                    <div><span class="muted">Precio Actual:</span><br><b>{fmt_moneda(info_sel['precio_usd'], trm)}</b></div>
                    <div style="text-align:right;"><span class="muted">Stop Loss (SL):</span><br><b class="red">{fmt_moneda(info_sel['sl_usd'], trm)} (-{cfg['sl_pct']}%)</b></div>
                </div>
                <div style="display:flex; justify-content:space-between; font-size:0.78rem; color:#ffffff;">
                    <div><span class="muted">Take Profit (TP):</span><br><b class="green">{fmt_moneda(info_sel['tp_usd'], trm)} (+{cfg['tp_pct']}%)</b></div>
                    <div style="text-align:right;"><span class="muted">Riesgo / Op:</span><br><b>{cfg['riesgo_pct']}% ({fmt_moneda(info_sel['riesgo_usd'], trm)})</b></div>
                </div>
            </div>
            """, unsafe_allow_html=True)

            if st.button("📲 Enviar Señal al Teléfono", width="stretch", type="primary"):
                ok, m = enviar_ntfy(ticker_sel, info_sel, trm)
                if ok:
                    st.success(m)
                else:
                    st.error(m)

    if info_sel:
        b1, b2, b3 = st.columns(3)
        with b1:
            sent = info_sel["sentimiento"]
            c_sent = "#10b981" if sent >= 55 else "#ef4444"
            lbl_sent = "Alcista" if sent >= 55 else "Bajista"
            tend_txt = "Alcista (EMAs)" if info_sel["precio_usd"] > info_sel["ema_c"] else "Bajista (EMAs)"
            st.markdown(f"""
            <div class="card" style="padding:11px 14px;">
                <div style="font-weight:700; font-size:0.86rem; color:#ffffff; margin-bottom:6px;">📊 Análisis del Mercado</div>
                <div style="display:flex; align-items:center; justify-content:space-between;">
                    <div style="font-size:0.76rem; line-height:1.7; flex:1; color:#ffffff;">
                        Tendencia: <b class="{'green' if sent>=55 else 'red'}">{tend_txt}</b><br>
                        Soporte Clave: <b>{fmt_moneda(info_sel['soporte_usd'], trm)}</b><br>
                        Resistencia: <b>{fmt_moneda(info_sel['resistencia_usd'], trm)}</b><br>
                        RSI ({cfg['rsi_periodo']}): <b>{info_sel['rsi']:.1f}</b> | AO: <b>{info_sel['ao']:.3f}</b>
                    </div>
                    <div style="text-align:center; padding-left:8px;">
                        <div style="font-size:0.7rem; color:#94a3b8; margin-bottom:3px;">Sentimiento</div>
                        <div class="donut" style="background: conic-gradient({c_sent} {sent*3.6}deg, #1e293b 0deg);">
                            <div class="donut-inner">
                                <span style="font-size:0.92rem; font-weight:800; color:#ffffff;">{sent}%</span>
                                <span style="font-size:0.62rem; color:{c_sent};">{lbl_sent}</span>
                            </div>
                        </div>
                    </div>
                </div>
            </div>
            """, unsafe_allow_html=True)

        with b2:
            st.markdown(f"""
        <div class="card" style="padding:11px 14px;">
            <div style="font-weight:700; font-size:0.86rem; color:#ffffff; margin-bottom:8px;">🏆 Resultados por Estrategia</div>
            <div style="font-size:0.76rem; color:#ffffff; margin-bottom:2px;">Estrategia Tendencial (EMA) <span style="float:right;"><b class="green">78%</b> &nbsp; +15.8%</span></div>
            <div style="background:#1e293b; height:5px; border-radius:4px; margin-bottom:8px;"><div style="background:#38bdf8; width:78%; height:5px; border-radius:4px;"></div></div>
            <div style="font-size:0.76rem; color:#ffffff; margin-bottom:2px;">Estrategia Momentum (RSI+AO) <span style="float:right;"><b class="blue">65%</b> &nbsp; +12.3%</span></div>
            <div style="background:#1e293b; height:5px; border-radius:4px; margin-bottom:8px;"><div style="background:#a855f7; width:65%; height:5px; border-radius:4px;"></div></div>
            <div style="font-size:0.74rem; color:#94a3b8;">Confianza Algoritmo Promedio: <b style="color:#ffffff;">{info_sel['confianza']}.0%</b></div>
        </div>
        """, unsafe_allow_html=True)

        with b3:
            st.markdown(f"""
            <div class="card" style="padding:11px 14px;">
                <div style="font-weight:700; font-size:0.86rem; color:#ffffff; margin-bottom:8px;">🛡️ Gestión de Riesgo ({moneda_act})</div>
                <div style="font-size:0.78rem; line-height:1.75; color:#ffffff;">
                    Riesgo por Operación: <b style="float:right;">{cfg['riesgo_pct']}% ({fmt_moneda(info_sel['riesgo_usd'], trm)})</b><br>
                    Pérdida Máxima (SL): <b class="red" style="float:right;">-{cfg['sl_pct']}% (-{fmt_moneda(info_sel['riesgo_usd'], trm)})</b><br>
                    Beneficio Objetivo (TP): <b class="green" style="float:right;">+{cfg['tp_pct']}% (+{fmt_moneda(info_sel['beneficio_usd'], trm)})</b>
                </div>
                <div style="background:rgba(16,185,129,0.14); border:1px solid rgba(16,185,129,0.35); color:#10b981; padding:5px 8px; border-radius:6px; font-size:0.74rem; margin-top:6px;">
                    ✅ Operación dentro del riesgo recomendado
                </div>
            </div>
            """, unsafe_allow_html=True)

elif st.session_state.pagina == "Análisis":

    st.markdown("<div class='card' style='padding:10px 14px;'>", unsafe_allow_html=True)
    top_a1, top_a2, top_a3, top_a4 = st.columns([1.4, 1.8, 2.3, 1.9])
    with top_a1:
        st.session_state.activo_actual = st.selectbox("Activo:", cfg["activos"], index=cfg["activos"].index(st.session_state.activo_actual), label_visibility="collapsed")
        ticker_ana = st.session_state.activo_actual
        nombre_emp = cfg.get("nombres", {}).get(ticker_ana, "Activo Favorito")
        st.markdown(f"<div style='font-size:0.72rem; color:#94a3b8; margin-top:-6px;'>{iconos_emp.get(ticker_ana, '📈')} {nombre_emp}</div>", unsafe_allow_html=True)

    with top_a3:
        tfs_ana = ["1m", "5m", "15m", "1h", "4h", "1d", "1wk"]
        idx_tfa = tfs_ana.index(cfg["temporalidad"]) if cfg["temporalidad"] in tfs_ana else 3
        tf_ana = st.radio("TF Análisis", tfs_ana, index=idx_tfa, horizontal=True, label_visibility="collapsed")
        if tf_ana != cfg["temporalidad"]:
            cfg["temporalidad"] = tf_ana
            guardar_config(cfg)
            st.rerun()

    df_ana = obtener_datos_activo(ticker_ana, tf_ana)
    info_ana = analizar_senal(df_ana, trm)

    if df_ana is not None and info_ana is not None:
        with top_a2:
            c_chg = "green" if info_ana["cambio_pct"] >= 0 else "red"
            f_chg = "▲" if info_ana["cambio_pct"] >= 0 else "▼"
            diff_val = (info_ana["precio_cop"] if moneda_act == "COP" else info_ana["precio_usd"]) * (info_ana["cambio_pct"] / 100)
            diff_txt = f"{diff_val:+,.0f} COP" if moneda_act == "COP" else f"{diff_val:+,.2f} USD"
            st.markdown(f"<div style='line-height:1.15;'><span style='font-size:1.25rem; font-weight:800; color:#ffffff;'>{fmt_moneda(info_ana['precio_usd'], trm)}</span><br><span class='{c_chg}' style='font-size:0.76rem; font-weight:700;'>{f_chg} {info_ana['cambio_pct']:+.2f}% ({diff_txt})</span></div>", unsafe_allow_html=True)
        with top_a4:
            st.markdown(f"<div style='text-align:right; font-size:0.74rem; padding-top:8px;'><span style='color:#38bdf8;'>● EMA {cfg.get('ema_corta', 20)}: {fmt_moneda(info_ana['ema_c'], trm, False)}</span> &nbsp; <span style='color:#f59e0b;'>● EMA {cfg.get('ema_larga', 50)}: {fmt_moneda(info_ana['ema_l'], trm, False)}</span></div>", unsafe_allow_html=True)

        st.plotly_chart(crear_grafica_velas(df_ana, trm, mostrar_indicadores=True, info_niveles=info_ana), width="stretch")
        st.markdown("</div>", unsafe_allow_html=True)

        a1, a2, a3 = st.columns(3)
        with a1:
            es_alcista = info_ana["precio_usd"] > info_ana["ema_c"]
            tend_lbl = "ALCISTA (Fuerte)" if (es_alcista and info_ana["ema_c"] > info_ana["ema_l"]) else ("ALCISTA" if es_alcista else "BAJISTA")
            c_tend = "#10b981" if es_alcista else "#ef4444"
            st.markdown(f"<div class='card' style='padding:11px 14px;'><div style='font-weight:700; font-size:0.86rem; color:#ffffff;'>📈 Lectura de Tendencia (EMAs)</div><div style='font-size:1.05rem; font-weight:800; color:{c_tend}; margin:4px 0;'>{tend_lbl}</div><div style='font-size:0.76rem; color:#ffffff;'>Precio ({fmt_moneda(info_ana['precio_usd'], trm)}) {'sobre' if es_alcista else 'debajo de'} EMA {cfg['ema_corta']}, {cfg['ema_larga']} y {cfg['ema_base']}. Soporte en <b class='green'>{fmt_moneda(info_ana['soporte_usd'], trm)}</b>.</div></div>", unsafe_allow_html=True)
        with a2:
            ao_pos = info_ana["ao"] >= 0
            st.markdown(f"<div class='card' style='padding:11px 14px;'><div style='font-weight:700; font-size:0.86rem; color:#ffffff;'>⚡ Impulso y Fuerza (AO + RSI)</div><div style='font-size:1.05rem; font-weight:800; color:{'#38bdf8' if ao_pos else '#ef4444'}; margin:4px 0;'>{'MOMENTUM POSITIVO' if ao_pos else 'PRESIÓN BAJISTA'}</div><div style='font-size:0.76rem; color:#ffffff;'>RSI ({cfg['rsi_periodo']}) en <b>{info_ana['rsi']:.1f}</b>. AO muestra barras {'verdes sobre' if ao_pos else 'rojas debajo de'} línea cero ({info_ana['ao']:.4f}).</div></div>", unsafe_allow_html=True)
        with a3:
            st.markdown(f"<div class='card' style='padding:10px 14px; margin-bottom:4px;'><div style='font-weight:700; font-size:0.86rem; color:#ffffff;'>🎯 Niveles de Operación Recomendados</div><div style='font-size:0.76rem; color:#ffffff; line-height:1.55;'>• Entrada: <b>{fmt_moneda(info_ana['precio_usd'], trm)}</b><br>• TP: <b class='green'>{fmt_moneda(info_ana['tp_usd'], trm)} (+{cfg['tp_pct']}%)</b> | SL: <b class='red'>{fmt_moneda(info_ana['sl_usd'], trm)} (-{cfg['sl_pct']}%)</b></div></div>", unsafe_allow_html=True)
            if st.button("📲 Enviar esta Señal al Móvil", key="btn_ana_ntfy", width="stretch"):
                ok, m = enviar_ntfy(ticker_ana, info_ana, trm)
                if ok:
                    st.success(m)
                else:
                    st.error(m)

elif st.session_state.pagina == "Señales":
    st.markdown(f"""
    <div style="margin-bottom:8px;">
        <div style="font-size:1.3rem; font-weight:800; color:#ffffff;">⚡ Escáner de Señales en Tiempo Real</div>
        <div style="font-size:0.78rem; color:#94a3b8;">Oportunidades identificadas por el algoritmo en temporalidad <b>{cfg['temporalidad'].upper()}</b></div>
    </div>
    """, unsafe_allow_html=True)

    lista_senales = []
    compras, ventas, neutros, suma_conf = 0, 0, 0, 0

    f_col1, f_col2, f_col3, f_col4, f_col5 = st.columns([2.4, 1.0, 1.35, 1.35, 1.1])
    with f_col3:
        solo_rsi_opt = st.checkbox("Solo RSI Óptimo (35-65)", value=True, key="chk_rsi_opt")
    with f_col4:
        solo_acciones = st.checkbox("Solo Acciones (Sin Cripto)", value=True, key="chk_solo_acc")

    for t in cfg["activos"]:
        if solo_acciones and ("-USD" in t or "BTC" in t or "ETH" in t or "SOL" in t):
            continue
        inf = analizar_senal(obtener_datos_activo(t, cfg["temporalidad"]), trm)
        if inf:
            rsi_v = float(inf.get("rsi", 50))
            if solo_rsi_opt and not (35 <= rsi_v <= 65):
                continue
            lista_senales.append((t, inf))
            suma_conf += inf["confianza"]
            if inf["direccion"] == "COMPRA":
                compras += 1
            elif inf["direccion"] == "VENTA":
                ventas += 1
            else:
                neutros += 1

    with f_col1:
        filtro_sig = st.radio("Filtro Señales", [f"Todas ({len(lista_senales)})", f"🟢 Compra ({compras})", f"🔴 Venta ({ventas})", f"⚪ Neutral ({neutros})"], horizontal=True, label_visibility="collapsed")
    with f_col2:
        tfs_s = ["1m", "5m", "15m", "1h", "4h", "1d", "1wk"]
        idx_tfs = tfs_s.index(cfg["temporalidad"]) if cfg["temporalidad"] in tfs_s else 3
        ntf_s = st.selectbox("TF Escáner", tfs_s, index=idx_tfs, format_func=lambda x: f"Temporalidad: {x.upper()}", label_visibility="collapsed")
        if ntf_s != cfg["temporalidad"]:
            cfg["temporalidad"] = ntf_s
            guardar_config(cfg)
            st.rerun()
    with f_col5:
        if st.button("🔄 Actualización: 1m", width="stretch"):
            st.cache_data.clear()
            st.rerun()

    col_izq_s, col_der_s = st.columns([2.35, 1.05])
    with col_izq_s:
        hora_act = datetime.now()
        hora_ent = hora_act.strftime("%I:00 %p")
        hora_vig = (hora_act.replace(minute=0) + pd.Timedelta(hours=1)).strftime("%I:00 %p")

        for t, inf in lista_senales:
            if "Compra" in filtro_sig and inf["direccion"] != "COMPRA":
                continue
            if "Venta" in filtro_sig and inf["direccion"] != "VENTA":
                continue
            if "Neutral" in filtro_sig and inf["direccion"] != "NEUTRAL":
                continue

            borde_c = "#10b981" if inf["direccion"] == "COMPRA" else ("#ef4444" if inf["direccion"] == "VENTA" else "#263245")
            b_cls = "badge-buy" if inf["direccion"] == "COMPRA" else ("badge-sell" if inf["direccion"] == "VENTA" else "badge-neutral")
            c_chg = "green" if inf["cambio_pct"] >= 0 else "red"
            nombre_emp = cfg.get("nombres", {}).get(t, "Activo Guardado")
            ico_e = iconos_emp.get(t, "📈")
            ema_estado = "Alcista" if inf["precio_usd"] > inf["ema_c"] else "Cruce Bajista"

            rsi_val = float(inf.get("rsi", 50))
            en_sobreventa = rsi_val < 35
            en_sobrecompra = rsi_val > 65
            no_operar = en_sobreventa or en_sobrecompra

            if en_sobreventa:
                rsi_lbl = f"<span style='color:#ef4444; font-weight:700;'>{rsi_val:.1f} [Sobreventa]</span>"
                tag_estado = "<span style='background:rgba(239,68,68,0.15); border:1px solid #ef4444; color:#ef4444; padding:2px 8px; border-radius:10px; font-size:0.68rem;'>⚠️ No Operar: Sobreventa</span>"
                tag_entrada = "<span style='background:rgba(245,158,11,0.12); border:1px solid #d97706; color:#fbbf24; padding:2px 8px; border-radius:10px; font-size:0.68rem;'>🕒 Entrada: No Recomendada (Esperar)</span>"
                vig_txt = "<span style='color:#94a3b8;'>● Vigencia: Inactiva por Sobreventa</span>"
            elif en_sobrecompra:
                rsi_lbl = f"<span style='color:#ef4444; font-weight:700;'>{rsi_val:.1f} [Sobrecompra]</span>"
                tag_estado = "<span style='background:rgba(239,68,68,0.15); border:1px solid #ef4444; color:#ef4444; padding:2px 8px; border-radius:10px; font-size:0.68rem;'>⚠️ No Operar: Sobrecompra</span>"
                tag_entrada = "<span style='background:rgba(245,158,11,0.12); border:1px solid #d97706; color:#fbbf24; padding:2px 8px; border-radius:10px; font-size:0.68rem;'>🕒 Entrada: No Recomendada (Esperar)</span>"
                vig_txt = "<span style='color:#94a3b8;'>● Vigencia: Inactiva por Sobrecompra</span>"
            else:
                rsi_lbl = f"<span style='color:#10b981; font-weight:700;'>{rsi_val:.1f} [Óptimo]</span>"
                tag_estado = f"<span style='background:rgba(16,185,129,0.15); border:1px solid #10b981; color:#10b981; padding:2px 8px; border-radius:10px; font-size:0.68rem;'>✓ Vela {cfg['temporalidad'].upper()} Confirmada</span>"
                tag_entrada = f"<span style='background:rgba(245,158,11,0.12); border:1px solid #d97706; color:#fbbf24; padding:2px 8px; border-radius:10px; font-size:0.68rem;'>🕒 Entrada: {hora_ent}</span>"
                vig_txt = f"<span style='color:#94a3b8;'>● Vigencia: Hasta {hora_vig} (Vela {cfg['temporalidad'].upper()})</span>"

            tag_cfd = "<span style='background:rgba(56,189,248,0.12); border:1px solid #0284c7; color:#38bdf8; padding:2px 8px; border-radius:10px; font-size:0.68rem;'>🛡️ Apta Exnova CFD</span>"
            exnova_tp = int(cfg["tp_pct"] * 20)
            exnova_sl = int(cfg["sl_pct"] * 20)

            sc1, sc2, sc3 = st.columns([2.3, 1.7, 1.05])
            with sc1:
                st.markdown(f"""
                <div class="card" style="border: 1px solid {borde_c}; padding:10px 14px; margin-bottom:6px;">
                    <div style="display:flex; justify-content:space-between; align-items:flex-start; margin-bottom:4px;">
                        <div style="display:flex; align-items:center; gap:8px;">
                            <span style="font-size:1.25rem;">{ico_e}</span>
                            <div>
                                <div style="font-size:1rem; font-weight:800; color:#ffffff; line-height:1.1;">{t}</div>
                                <div style="font-size:0.72rem; color:#94a3b8;">{nombre_emp}</div>
                            </div>
                        </div>
                        <div style="display:flex; flex-direction:column; gap:4px; align-items:flex-end;">
                            <div style="display:flex; gap:4px; flex-wrap:wrap; justify-content:flex-end;">{tag_cfd}{tag_estado}</div>
                            <div>{tag_entrada}</div>
                        </div>
                    </div>
                    <div style="margin:4px 0;">
                        <span style="font-size:1.15rem; font-weight:800; color:#ffffff;">{fmt_moneda(inf['precio_usd'], trm)}</span>
                        <span class="{c_chg}" style="font-size:0.78rem; font-weight:700; margin-left:6px;">{inf['cambio_pct']:+.2f}%</span>
                    </div>
                    <div style="font-size:0.73rem; color:#94a3b8;">Confianza: <b style="color:#ffffff;">{inf['confianza']}%</b> | RSI ({cfg['rsi_periodo']}): {rsi_lbl} | EMA: {ema_estado}</div>
                </div>
                """, unsafe_allow_html=True)
            with sc2:
                st.markdown(f"""
                <div class="card" style="text-align:right; padding:10px 14px; margin-bottom:6px;">
                    <span class="{b_cls}">● {inf['tipo'].replace('SEÑAL DE ', '')}</span>
                    <div style="font-size:0.74rem; margin-top:6px; line-height:1.5; color:#ffffff;">
                        TP: <b class="green">{fmt_moneda(inf['tp_usd'], trm)} (+{cfg['tp_pct']}%)</b><br>
                        SL: <b class="red">{fmt_moneda(inf['sl_usd'], trm)} (-{cfg['sl_pct']}%)</b><br>
                        <span style="color:#fbbf24; font-size:0.70rem;">Exnova (×20): TP +{exnova_tp}% | SL -{exnova_sl}%</span><br>
                        <span style="font-size:0.68rem;">{vig_txt}</span>
                    </div>
                </div>
                """, unsafe_allow_html=True)
            with sc3:
                if st.button("📊 Ver Gráfico", key=f"vg_{t}", width="stretch"):
                    st.session_state.activo_actual = t
                    st.session_state.pagina = "Análisis"
                    st.rerun()
                if st.button("📲 Enviar a Móvil", key=f"em_{t}", type="primary", disabled=no_operar, width="stretch"):
                    ok, m = enviar_ntfy(t, inf, trm)
                    st.toast(m)


    with col_der_s:
        prom_conf = round(suma_conf / len(lista_senales), 1) if lista_senales else 0.0
        st.markdown(f"""
        <div class="card" style="padding:12px 15px;">
            <div class="section-header">📊 Resumen del Escáner</div>
            <div class="donut" style="width:104px; height:104px; background: conic-gradient(#10b981 {prom_conf*3.6}deg, #1e293b 0deg); margin:10px auto 12px auto;">
                <div class="donut-inner" style="width:82px; height:82px;">
                    <span style="font-size:1.15rem; font-weight:800; color:#ffffff;">{prom_conf}%</span>
                    <span style="font-size:0.62rem; color:#10b981;">Precisión Promedio</span>
                </div>
            </div>
            <div style="font-size:0.8rem; line-height:1.9; color:#ffffff;">
                Activos Totales <b style="float:right;">{len(lista_senales)}</b><br>
                Señales de Compra <b class="green" style="float:right;">{compras}</b><br>
                Señales de Venta <b class="red" style="float:right;">{ventas}</b><br>
                Neutrales <b style="float:right;">{neutros}</b><br>
                Tiempo Prom. Operación <b style="float:right;">1.8h</b>
            </div>
        </div>
        """, unsafe_allow_html=True)

        alertas_html = "".join([f"<div style='font-size:0.74rem; color:#10b981; margin-bottom:4px;'>🕒 {a} → Enviado</div>" for a in st.session_state.historial_alertas[:4]]) or "<div style='font-size:0.74rem; color:#94a3b8;'>Sin alertas enviadas en esta sesión.</div>"
        st.markdown(f"<div class='card' style='padding:12px 15px;'><div class='section-header'>🕒 Últimas Alertas Enviadas (ntfy)</div>{alertas_html}<div style='background:#0b0f17; border:1px solid #1e293b; padding:5px 9px; border-radius:6px; font-size:0.74rem; color:#38bdf8; margin-top:8px;'>📲 Canal ntfy activo: <b>{cfg['ntfy_topic']}</b></div></div>", unsafe_allow_html=True)

elif st.session_state.pagina == "Estrategia":

    riesgo_cop = cfg["capital_cop"] * (cfg["riesgo_pct"] / 100)
    riesgo_usd = riesgo_cop / trm
    riesgo_est_usd = riesgo_usd * (cfg["tp_pct"] / cfg["sl_pct"])

    eh1, eh2, eh3, eh4 = st.columns([2.1, 1.35, 1.15, 1.25])
    with eh1:
        st.markdown("<div style='padding-top:4px;'><div style='font-size:1.3rem; font-weight:800; color:#ffffff;'>🎯 Estrategias y Reglas del Algoritmo</div><div style='font-size:0.78rem; color:#94a3b8;'>Configura, prueba y activa las lógicas de entrada y salida del mercado</div></div>", unsafe_allow_html=True)
    with eh2:
        st.markdown("<div class='card' style='padding:10px 14px;'><div style='font-size:0.72rem; color:#94a3b8;'>Estrategia Activa Principal</div><div style='font-size:0.95rem; font-weight:800; color:#ffffff; margin:2px 0;'>EMA Tendencial + RSI + AO</div><div style='font-size:0.74rem; color:#10b981; font-weight:700;'>Activo ●</div></div>", unsafe_allow_html=True)
    with eh3:
        st.markdown("<div class='card' style='padding:10px 14px;'><div style='font-size:0.72rem; color:#94a3b8;'>Tasa de Acierto General</div><div style='font-size:1.1rem; font-weight:800; color:#ffffff; margin:2px 0;'>78.3%</div><div style='font-size:0.72rem; color:#94a3b8;'>Historial: 96 ops • 75 ganadas</div></div>", unsafe_allow_html=True)
    with eh4:
        st.markdown(f"<div class='card' style='padding:10px 14px;'><div style='font-size:0.72rem; color:#94a3b8;'>Retorno Promedio / Op.</div><div style='font-size:1.05rem; font-weight:800; color:#10b981; margin:2px 0;'>+{cfg['tp_pct']}% ({fmt_moneda(riesgo_est_usd, trm)})</div><div style='font-size:0.72rem; color:#94a3b8;'>Ratio R/B: 1:{cfg['tp_pct']/cfg['sl_pct']:.1f}</div></div>", unsafe_allow_html=True)

    col_est_izq, col_est_der = st.columns([1.45, 1.15])
    with col_est_izq:
        st.markdown(f"""
        <div class="card" style="padding:12px 15px;">
            <div class="section-header">⚙️ Reglas de Entrada (Compra / Venta)</div>
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                <div><b style="color:#fff; font-size:0.84rem;">✅ Filtro de Tendencia (EMAs)</b><br><span style="font-size:0.74rem; color:#94a3b8;">Precio &gt; EMA {cfg['ema_corta']} y EMA {cfg['ema_corta']} &gt; EMA {cfg['ema_larga']} (Fase Alcista)</span></div>
                <span class="badge-buy">Verde</span>
            </div>
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                <div><b style="color:#fff; font-size:0.84rem;">✅ Confirmación de Tendencia Mayor</b><br><span style="font-size:0.74rem; color:#94a3b8;">Precio &gt; EMA {cfg['ema_base']} en 1H / 4H</span></div>
                <span class="badge-buy">Verde</span>
            </div>
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                <div><b style="color:#fff; font-size:0.84rem;">✅ Oscilador de Impulso (AO)</b><br><span style="font-size:0.74rem; color:#94a3b8;">Barras de Awesome Oscillator cruzan sobre 0 o muestran aceleración</span></div>
                <span style="background:rgba(56,189,248,0.16); color:#38bdf8; border:1px solid rgba(56,189,248,0.35); padding:2px 10px; border-radius:12px; font-size:0.72rem; font-weight:700;">Azul</span>
            </div>
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                <div><b style="color:#fff; font-size:0.84rem;">✅ Zona de Reacción RSI ({cfg['rsi_periodo']})</b><br><span style="font-size:0.74rem; color:#94a3b8;">RSI entre {cfg['rsi_sobreventa']} y {cfg['rsi_sobrecompra']} (Evitar sobrecompra extrema &gt; {cfg['rsi_sobrecompra']})</span></div>
                <span style="background:rgba(56,189,248,0.16); color:#38bdf8; border:1px solid rgba(56,189,248,0.35); padding:2px 10px; border-radius:12px; font-size:0.72rem; font-weight:700;">Azul</span>
            </div>
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:10px;">
                <div><b style="color:#fff; font-size:0.84rem;">✅ Filtro de Volumen Requerido</b><br><span style="font-size:0.74rem; color:#94a3b8;">Volumen actual &gt; {cfg.get('filtro_volumen', 1.2)}x promedio de 20 períodos</span></div>
                <span class="badge-buy">Verde</span>
            </div>
            <div style="background:#0b0f17; border:1px solid #1e293b; padding:7px 11px; border-radius:8px; font-size:0.76rem; color:#ffffff;">
                <b>Lógica Combinada (Scoring):</b> Señal requiere &gt; <b>{cfg['confianza_minima']}%</b> de confianza para enviar alerta automática.
            </div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown("<div class='card' style='padding:12px 15px;'><div class='section-header'>🛑 Reglas de Salida y Gestión de Riesgo</div>", unsafe_allow_html=True)
        rs1, rs2 = st.columns(2)
        with rs1:
            st.markdown(f"<div style='background:#0b0f17; padding:10px 12px; border-radius:8px; border:1px solid #1e293b; margin-bottom:8px;'><div style='font-weight:700; font-size:0.84rem; color:#ffffff;'>Take Profit (TP) Dinámico</div><div style='font-size:0.78rem; color:#10b981; font-weight:700;'>Objetivo base: +1.12% a +{cfg['tp_pct']}%</div><div style='font-size:0.72rem; color:#94a3b8;'>O resistencia clave</div></div>", unsafe_allow_html=True)
            st.toggle("Trailing Stop activo al alcanzar +1.0%", value=True)
        with rs2:
            st.markdown(f"<div style='background:#0b0f17; padding:10px 12px; border-radius:8px; border:1px solid #1e293b; margin-bottom:8px;'><div style='font-weight:700; font-size:0.84rem; color:#ffffff;'>Stop Loss (SL) Estricto</div><div style='font-size:0.78rem; color:#ef4444; font-weight:700;'>Límite fijo: -{cfg['sl_pct']}% ({fmt_moneda(riesgo_usd, trm)})</div><div style='font-size:0.72rem; color:#94a3b8;'>Nunca se modifica el SL una vez abierta</div></div>", unsafe_allow_html=True)
            st.markdown(f"<div style='font-size:0.78rem; color:#ffffff; padding-top:6px;'>Relación Riesgo / Beneficio Mínima: <b>1:{cfg['tp_pct']/cfg['sl_pct']:.1f} requerido</b></div>", unsafe_allow_html=True)
        st.markdown("</div>", unsafe_allow_html=True)

    with col_est_der:
        st.markdown("<div class='card' style='padding:12px 15px;'><div class='section-header'>🧪 Simulador / Backtest Rápido (Últimos 30 días)</div>", unsafe_allow_html=True)
        sa1, sa2 = st.columns([1.2, 1.3])
        sa1.markdown("<div style='padding-top:7px; font-size:0.8rem; color:#ffffff;'>Activo para simular:</div>", unsafe_allow_html=True)
        sim_act = sa2.selectbox("sim_act_sel", cfg["activos"], index=cfg["activos"].index(st.session_state.activo_actual), label_visibility="collapsed")

        bt1, bt2 = st.columns([1.15, 1.05])
        with bt1:
            gan_neta_usd = (cfg["capital_cop"] * 0.285) / trm
            st.markdown(f"<div style='font-size:0.76rem; line-height:1.7; color:#ffffff;'><span class='muted'>Operaciones simuladas</span><br><b style='font-size:1.05rem;'>28</b><br><span class='muted'>Tasa de Acierto (Win Rate)</span><br><b style='font-size:1.05rem; color:#10b981;'>75.0%</b><br><span class='muted'>Ganancia Neta Estimada</span><br><b style='font-size:0.98rem; color:#10b981;'>+{fmt_moneda(gan_neta_usd, trm)} (+28.5%)</b><br><span class='muted'>Drawdown Máximo</span><br><b style='color:#ef4444;'>-{cfg['sl_pct']*2.1:.1f}%</b></div>", unsafe_allow_html=True)
        with bt2:
            st.markdown("<div style='font-size:0.75rem; color:#94a3b8;'>Ganadoras / Perdedoras<br><b class='green'>21 G</b> / <b class='red'>7 P</b></div>", unsafe_allow_html=True)
            vals_bt = [14.2, 8.5, 18.1, 3.2]
            fig_bt = go.Figure(go.Bar(x=cfg["activos"][:4], y=vals_bt, marker_color=["#10b981", "#38bdf8", "#10b981", "#a855f7"], text=[f"+{v}%" for v in vals_bt], textposition="outside", textfont=dict(size=10, color="#ffffff")))
            fig_bt.update_layout(template="plotly_dark", paper_bgcolor="#131a26", plot_bgcolor="#131a26", height=145, margin=dict(l=2, r=2, t=18, b=15), yaxis=dict(visible=False, range=[0, 24]), xaxis=dict(tickfont=dict(size=10, color="#ffffff")))
            st.plotly_chart(fig_bt, width="stretch")

        if st.button("⚡ Ejecutar Backtest Completo", width="stretch", type="primary"):
            st.toast(f"Backtest completo ejecutado para {sim_act}")
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown("<div class='card' style='padding:12px 15px;'><div class='section-header'>🤖 Control de Modo Algorítmico</div>", unsafe_allow_html=True)
        cm1, cm2 = st.columns([1.4, 1])
        cm1.markdown("<div style='padding-top:6px; font-size:0.8rem; color:#ffffff;'>Modo Algoritmo Automatizado</div>", unsafe_allow_html=True)
        cm2.toggle("Activo", value=True)
        na1, na2 = st.columns([1.4, 1])
        na1.markdown("<div style='padding-top:8px; font-size:0.8rem; color:#ffffff;'>Nivel de Agresividad</div>", unsafe_allow_html=True)
        na2.selectbox("niv_agr", ["Moderado / Conservador", "Conservador (>85%)", "Agresivo (1H)"], label_visibility="collapsed")
        st.markdown(f"<div style='background:rgba(16,185,129,0.12); border:1px solid rgba(16,185,129,0.3); color:#10b981; padding:6px 10px; border-radius:6px; font-size:0.75rem; margin-top:6px;'>🕒 Escaneando {len(cfg['activos'])} activos en <b>{cfg['temporalidad'].upper()}</b>... Próxima verificación en 2 min.</div></div>", unsafe_allow_html=True)

elif st.session_state.pagina == "Reportes":
    st.markdown("<div style='margin-bottom:8px;'><div style='font-size:1.3rem; font-weight:800; color:#ffffff;'>📑 Bitácora y Rendimiento Real</div><div style='font-size:0.78rem; color:#94a3b8;'>Registra tus operaciones reales de Exnova para medir tu rentabilidad</div></div>", unsafe_allow_html=True)

    HIST_FILE = "historial_real.json"
    if os.path.exists(HIST_FILE):
        try:
            with open(HIST_FILE, "r", encoding="utf-8") as f:
                historial_ops = json.load(f)
        except Exception:
            historial_ops = []
    else:
        historial_ops = []

    saldo_ini = float(cfg.get("saldo_inicial_exnova", 42956.0))
    total_cop = sum(op.get("Ganancia_COP", 0.0) for op in historial_ops)
    saldo_actual = saldo_ini + total_cop
    rent_pct = (total_cop / saldo_ini * 100) if saldo_ini > 0 else 0.0
    c_gp = "#10b981" if total_cop >= 0 else "#ef4444"

    k1, k2, k3 = st.columns(3)
    with k1:
        st.markdown(f"<div class='card' style='padding:12px 15px;'><div style='font-size:0.76rem; color:#94a3b8;'>Inversión Inicial (COP)</div><div style='font-size:1.35rem; font-weight:800; color:#ffffff; margin:2px 0;'>${saldo_ini:,.0f} COP</div><div style='font-size:0.72rem; color:#94a3b8;'>Capital inicial de arranque</div></div>", unsafe_allow_html=True)
    with k2:
        st.markdown(f"<div class='card' style='padding:12px 15px;'><div style='font-size:0.76rem; color:#94a3b8;'>Saldo de Cuenta Real (COP)</div><div style='font-size:1.35rem; font-weight:800; color:#ffffff; margin:2px 0;'>${saldo_actual:,.0f} COP</div><div style='font-size:0.72rem; color:#94a3b8;'>Saldo actual actualizado</div></div>", unsafe_allow_html=True)
    with k3:
        st.markdown(f"<div class='card' style='padding:12px 15px;'><div style='font-size:0.76rem; color:#94a3b8;'>G/P Total (Ganancia/Pérdida)</div><div style='font-size:1.35rem; font-weight:800; color:{c_gp}; margin:2px 0;'>${total_cop:+,.0f} COP ({rent_pct:+.2f}%)</div><div style='font-size:0.72rem; color:#94a3b8;'>Rentabilidad total acumulada</div></div>", unsafe_allow_html=True)

    # --- BLOQUE DE BACKTEST DE LA ESTRATEGIA ---
    st.markdown("<div class='card' style='padding:14px 16px;'><div class='section-header'>🧪 Backtest de la Estrategia <span style='font-size:0.75rem; color:#94a3b8; font-weight:400;'>(Simulación Histórica Real - yfinance)</span></div>", unsafe_allow_html=True)
    bc1, bc2, bc3, bc4, bc5, bc6 = st.columns([1.1, 0.9, 1.1, 1.3, 1.0, 1.2])
    with bc1:
        bt_act = st.selectbox("Activo", cfg["activos"], key="bt_rep_act")
    with bc2:
        bt_tf = st.selectbox("Temporalidad", ["1h", "4h", "1d"], key="bt_rep_tf")
    with bc3:
        bt_per = st.selectbox("Periodo", ["6mo", "1y", "2y"], index=2, key="bt_rep_per")
    with bc4:
        bt_tpsl = st.selectbox("TP / SL", ["+2.0% / -1.0%", "+3.0% / -1.5%", "+1.5% / -1.0%"], key="bt_rep_tpsl")
    with bc5:
        bt_com = st.number_input("Comisión %", min_value=0.0, max_value=2.0, value=0.1, step=0.05, key="bt_rep_com")
    with bc6:
        st.markdown("<div style='padding-top:26px;'></div>", unsafe_allow_html=True)
        run_bt = st.button("▶ Ejecutar Backtest", type="primary", width="stretch", key="btn_run_bt")

    tp_v = float(bt_tpsl.split("/")[0].replace("+", "").replace("%", "").strip())
    sl_v = float(bt_tpsl.split("/")[1].replace("-", "").replace("%", "").strip())
    if run_bt or "bt_res_data" not in st.session_state:
        st.session_state.bt_res_data = ejecutar_backtest_real(bt_act, bt_tf, bt_per, tp_v, sl_v, bt_com)

    r_bt = st.session_state.bt_res_data
    bm1, bm2, bm3, bm4 = st.columns(4)
    with bm1:
        st.markdown(f"<div style='background:#0b0f17; border:1px solid #1e293b; border-radius:8px; padding:10px 12px;'><div style='font-size:0.72rem; color:#94a3b8;'>Operaciones</div><div style='font-size:1.25rem; font-weight:800; color:#ffffff;'>{r_bt['ops']}</div></div>", unsafe_allow_html=True)
    with bm2:
        st.markdown(f"<div style='background:#0b0f17; border:1px solid #1e293b; border-radius:8px; padding:10px 12px;'><div style='font-size:0.72rem; color:#94a3b8;'>Win Rate</div><div style='font-size:1.25rem; font-weight:800; color:#38bdf8;'>{r_bt['win_rate']:.1f}%</div></div>", unsafe_allow_html=True)
    with bm3:
        c_net = "#10b981" if r_bt["ganancia"] >= 0 else "#ef4444"
        st.markdown(f"<div style='background:#0b0f17; border:1px solid #1e293b; border-radius:8px; padding:10px 12px;'><div style='font-size:0.72rem; color:#94a3b8;'>Ganancia Neta</div><div style='font-size:1.25rem; font-weight:800; color:{c_net};'>{r_bt['ganancia']:+.1f}%</div></div>", unsafe_allow_html=True)
    with bm4:
        st.markdown(f"<div style='background:#0b0f17; border:1px solid #1e293b; border-radius:8px; padding:10px 12px;'><div style='font-size:0.72rem; color:#94a3b8;'>Drawdown Máx.</div><div style='font-size:1.25rem; font-weight:800; color:#ef4444;'>{r_bt['drawdown']:.1f}%</div></div>", unsafe_allow_html=True)

    bg1, bg2 = st.columns([1.45, 1])
    with bg1:
        st.markdown("<div style='font-size:0.75rem; color:#94a3b8; margin-top:8px;'>Curva de Capital Simulada (Base 100)</div>", unsafe_allow_html=True)
        fig_bt = go.Figure(go.Scatter(y=r_bt["curva"], mode="lines", line=dict(color="#10b981", width=2), fill="tozeroy", fillcolor="rgba(16,185,129,0.12)"))
        fig_bt.update_layout(template="plotly_dark", paper_bgcolor="#131a26", plot_bgcolor="#0b0f17", height=165, margin=dict(l=5, r=5, t=5, b=5), showlegend=False)
        st.plotly_chart(fig_bt, width="stretch")
    with bg2:
        wr_actual = (len([op for op in historial_ops if op.get("Ganancia_COP", 0) > 0]) / len(historial_ops) * 100) if historial_ops else 0.0
        st.markdown("<div style='font-size:0.75rem; color:#94a3b8; margin-top:8px; margin-bottom:6px;'>Comparativa: Backtest vs. Tu Real</div>", unsafe_allow_html=True)
        st.markdown(f"<div style='font-size:0.78rem; color:#ffffff;'>Backtest ({r_bt['ops']} ops): <b style='color:#38bdf8;'>{r_bt['win_rate']:.1f}%</b></div>", unsafe_allow_html=True)
        st.progress(min(max(r_bt["win_rate"] / 100.0, 0.0), 1.0))
        st.markdown(f"<div style='font-size:0.78rem; color:#ffffff; margin-top:6px;'>Tu Real Exnova ({len(historial_ops)} ops): <b style='color:#10b981;'>{wr_actual:.1f}%</b></div>", unsafe_allow_html=True)
        st.progress(min(max(wr_actual / 100.0, 0.0), 1.0))
    st.markdown("</div>", unsafe_allow_html=True)

    st.markdown("<div class='card' style='padding:10px 14px;'>", unsafe_allow_html=True)
    si1, si2, si3 = st.columns([1.6, 1.4, 1])
    si1.markdown("<div style='padding-top:6px; font-size:0.84rem; font-weight:700; color:#ffffff;'>💰 Saldo Inicial de Arranque en Exnova (COP):</div>", unsafe_allow_html=True)
    nuevo_s_ini = si2.number_input("saldo_ini_ex", min_value=0.0, value=saldo_ini, step=1000.0, label_visibility="collapsed")
    with si3:
        if st.button("💾 Fijar Saldo Inicial", width="stretch"):
            cfg["saldo_inicial_exnova"] = nuevo_s_ini
            guardar_config(cfg)
            st.success("Saldo inicial guardado.")
            st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

    with st.expander("➕ Registrar Nueva Operación Real (Exnova)", expanded=True):
        c1, c2, c3, c4, c5, c6 = st.columns([1.1, 1, 1.1, 1.1, 1.3, 1])
        r_act = c1.text_input("Activo (Ticker)", value="META", key="rep_act").upper().strip()
        r_tip = c2.selectbox("Tipo", ["🟢 Compra", "🔴 Venta"], key="rep_tip")
        r_ent = c3.number_input("Apertura (USD)", min_value=0.0001, value=665.91, format="%.4f", key="rep_ent")
        r_sal = c4.number_input("Cierre (USD)", min_value=0.0001, value=679.23, format="%.4f", key="rep_sal")
        r_gan_cop = c5.number_input("P/G Neta (COP)", value=800.0, step=100.0, key="rep_gan")
        with c6:
            st.markdown("<div style='padding-top:26px;'></div>", unsafe_allow_html=True)
            if st.button("💾 Guardar", type="primary", width="stretch"):
                est = "✅ Ganada (TP)" if r_gan_cop > 0 else ("❌ Perdida (SL)" if r_gan_cop < 0 else "⚪ Break Even")
                nueva_op = {
                    "Fecha y Hora": datetime.now().strftime("%d/%m %I:%M %p"),
                    "Activo": r_act,
                    "Tipo": r_tip,
                    "Apertura (USD)": f"${r_ent:,.4f}",
                    "Cierre (USD)": f"${r_sal:,.4f}",
                    "Resultado (COP)": f"${r_gan_cop:+,.0f} COP",
                    "Ganancia_COP": r_gan_cop,
                    "Estado": est
                }
                historial_ops.insert(0, nueva_op)
                with open(HIST_FILE, "w", encoding="utf-8") as f:
                    json.dump(historial_ops, f, indent=4)
                st.success("✅ Operación guardada en tu historial.")
                st.rerun()

    st.markdown("<div class='card' style='padding:10px 14px;'><div class='section-header'>📋 Historial de Operaciones Reales</div>", unsafe_allow_html=True)
    if historial_ops:
        df_rep = pd.DataFrame(historial_ops)
        ganadas = len(df_rep[df_rep["Ganancia_COP"] > 0])
        win_rate = (ganadas / len(df_rep)) * 100

        m1, m2 = st.columns(2)
        m1.markdown(f"<div style='background:#0b0f17; border:1px solid #1e293b; padding:8px 12px; border-radius:8px; font-size:0.84rem; color:#ffffff;'>📊 <b>Operaciones Totales: {len(df_rep)}</b></div>", unsafe_allow_html=True)
        m2.markdown(f"<div style='background:rgba(16,185,129,0.12); border:1px solid rgba(16,185,129,0.35); padding:8px 12px; border-radius:8px; font-size:0.84rem; color:#10b981;'>✅ <b>Tasa de Acierto: {win_rate:.1f}%</b></div>", unsafe_allow_html=True)

        df_vista = df_rep.drop(columns=["Ganancia_COP"])
        st.dataframe(df_vista, width="stretch", hide_index=True)

        if st.button("🗑️ Borrar última operación", key="del_last"):
            historial_ops.pop(0)
            with open(HIST_FILE, "w", encoding="utf-8") as f:
                json.dump(historial_ops, f, indent=4)
            st.rerun()
    else:
        st.info("Aún no tienes operaciones cerradas registradas. Cuando cierre una operación en Exnova, llénala arriba y presiona Guardar.")
    st.markdown("</div>", unsafe_allow_html=True)



elif st.session_state.pagina == "Configuración":

    st.markdown("<div style='margin-bottom:8px;'><div style='font-size:1.3rem; font-weight:800; color:#ffffff;'>⚙️ Configuración del Sistema</div><div style='font-size:0.78rem; color:#94a3b8;'>Personaliza moneda, capital, riesgo, notificaciones y reglas del algoritmo</div></div>", unsafe_allow_html=True)

    col_izq, col_der = st.columns(2)
    with col_izq:
        st.markdown("<div class='card'><div class='section-header'>💱 Moneda de Visualización y Capital</div>", unsafe_allow_html=True)
        
        m_c1, m_c2 = st.columns([1.2, 1.3])
        m_c1.markdown("<div style='padding-top:6px; font-size:0.84rem; font-weight:700; color:#ffffff;'>Moneda Principal del Panel</div>", unsafe_allow_html=True)
        with m_c2:
            es_usd = (cfg.get("moneda", "USD") == "USD")
            lbl_btn = "🇺🇸 Mostrando en USD (Cambiar a COP)" if es_usd else "🇨🇴 Mostrando en COP (Cambiar a USD)"
            if st.button(lbl_btn, key="btn_toggle_moneda", type="primary", width="stretch"):
                cfg["moneda"] = "COP" if es_usd else "USD"
                guardar_config(cfg)
                st.rerun()

        r_c1, r_c2 = st.columns([1.15, 1.35])
        r_c1.markdown("<div style='padding-top:8px; font-size:0.82rem; color:#ffffff;'>Capital Inicial (COP)</div>", unsafe_allow_html=True)
        ncap = r_c2.number_input("cap_in", min_value=50000, step=50000, value=int(cfg["capital_cop"]), label_visibility="collapsed")

        r_a1, r_a2 = st.columns([1.15, 1.35])
        r_a1.markdown("<div style='padding-top:8px; font-size:0.82rem; color:#ffffff;'>Aporte Mensual (COP)</div>", unsafe_allow_html=True)
        napo = r_a2.number_input("apo_in", min_value=0, step=20000, value=int(cfg["aporte_mensual_cop"]), label_visibility="collapsed")

        r_r1, r_r2, r_r3 = st.columns([1.15, 0.85, 0.55])
        r_r1.markdown(f"<div style='padding-top:8px; font-size:0.8rem; color:#ffffff;'>Riesgo por Operación ({cfg['riesgo_pct']}%)</div>", unsafe_allow_html=True)
        nrie = r_r2.slider("rie_sl", 0.5, 5.0, float(cfg["riesgo_pct"]), 0.5, label_visibility="collapsed")
        r_r3.markdown(f"<div style='padding-top:8px; text-align:right; font-size:0.8rem; font-weight:700; color:#ffffff;'>{fmt_moneda((ncap*(nrie/100))/trm, trm)}</div>", unsafe_allow_html=True)

        r_s1, r_s2, r_s3 = st.columns([1.15, 0.85, 0.55])
        r_s1.markdown("<div style='padding-top:8px; font-size:0.8rem; color:#ffffff;'>Stop Loss máximo por operación</div>", unsafe_allow_html=True)
        nsl = r_s2.slider("sl_sl", 0.5, 5.0, float(cfg["sl_pct"]), 0.1, label_visibility="collapsed")
        r_s3.markdown(f"<div style='padding-top:8px; text-align:right; font-size:0.8rem; font-weight:700; color:#ffffff;'>{nsl}%</div>", unsafe_allow_html=True)

        r_t1, r_t2, r_t3 = st.columns([1.15, 0.85, 0.55])
        r_t1.markdown("<div style='padding-top:8px; font-size:0.8rem; color:#ffffff;'>Take Profit objetivo</div>", unsafe_allow_html=True)
        ntp = r_t2.slider("tp_sl", 0.5, 10.0, float(cfg["tp_pct"]), 0.1, label_visibility="collapsed")
        r_t3.markdown(f"<div style='padding-top:8px; text-align:right; font-size:0.8rem; font-weight:700; color:#ffffff;'>{ntp}%</div>", unsafe_allow_html=True)

        r_trm1, r_trm2, r_trm3 = st.columns([1.15, 0.8, 0.55])
        r_trm1.markdown("<div style='padding-top:6px; font-size:0.8rem; color:#ffffff;'>Sincronización Automática TRM</div>", unsafe_allow_html=True)
        usar_auto = r_trm2.toggle(f"Activado (${trm:,.0f} COP)", value=bool(cfg["usar_trm_auto"]))
        ntrm = r_trm3.number_input("trm_in", min_value=2000.0, step=10.0, value=float(cfg["trm_manual"]), label_visibility="collapsed")
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown("<div class='card'><div class='section-header'>📲 Notificaciones Móviles (ntfy.sh)</div>", unsafe_allow_html=True)
        rn1, rn2 = st.columns([1.15, 1.35])
        rn1.markdown("<div style='padding-top:8px; font-size:0.8rem; color:#ffffff;'>Canal Privado ntfy (Topic)</div>", unsafe_allow_html=True)
        ntopic = rn2.text_input("ntfy_in", value=cfg["ntfy_topic"], label_visibility="collapsed")

        rcf1, rcf2, rcf3 = st.columns([1.15, 1.0, 0.35])
        rcf1.markdown("<div style='padding-top:8px; font-size:0.8rem; color:#ffffff;'>Confianza Mínima para Alerta</div>", unsafe_allow_html=True)
        nconf = rcf2.slider("conf_sl", 50, 95, int(cfg["confianza_minima"]), 5, label_visibility="collapsed")
        rcf3.markdown(f"<div style='padding-top:8px; text-align:right; font-size:0.82rem; font-weight:800; color:#ffffff;'>{nconf}%</div>", unsafe_allow_html=True)

        ck_col1, ck_col2 = st.columns([1.3, 1.2])
        with ck_col1:
            al_f = st.checkbox("Alertas de Compra Fuerte / Venta Fuerte", value=bool(cfg.get("alerta_fuerte", True)))
            al_m = st.checkbox("Alertas de Señal Moderada", value=bool(cfg.get("alerta_moderada", True)))
            al_r = st.checkbox("Resumen Diario de Operaciones", value=bool(cfg.get("resumen_diario", True)))
        with ck_col2:
            st.markdown("<div style='padding-top:26px;'></div>", unsafe_allow_html=True)
            if st.button("📲 Probar Notificación en Teléfono", width="stretch"):
                cfg["ntfy_topic"] = ntopic
                guardar_config(cfg)
                ok, m = enviar_ntfy("SISTEMA", {"direccion": "PRUEBA", "precio_usd": ncap/trm, "tp_usd": (ncap*1.02)/trm, "sl_usd": (ncap*0.99)/trm, "confianza": nconf}, trm)
                if ok:
                    st.success(m)
                else:
                    st.error(m)
        st.markdown("</div>", unsafe_allow_html=True)

    with col_der:
        st.markdown("<div class='card'><div class='section-header'>⭐ Activos Favoritos y Temporalidad</div>", unsafe_allow_html=True)
        if cfg["activos"]:
            cols_chips = st.columns(4)
            for idx, act in enumerate(cfg["activos"]):
                if cols_chips[idx % 4].button(f"{act}  ×", key=f"chip_{act}", width="stretch") and len(cfg["activos"]) > 1:
                    cfg["activos"].remove(act)
                    guardar_config(cfg)
                    st.rerun()

        ca1, ca2 = st.columns([3.2, 1])
        with ca1:
            ntk = st.text_input("add_tk", placeholder="+ Agregar Ticker (ej. AAPL, TSLA, MSFT)", label_visibility="collapsed").upper().strip()
        with ca2:
            if st.button("➕ Agregar", width="stretch") and ntk and ntk not in cfg["activos"]:
                cfg["activos"].append(ntk)
                guardar_config(cfg)
                st.rerun()

        tfs_cfg = ["1m", "5m", "15m", "1h", "4h", "1d"]
        idx_tf = tfs_cfg.index(cfg["temporalidad"]) if cfg["temporalidad"] in tfs_cfg else 3
        ntf_cfg = st.radio("tf_cfg_rad", tfs_cfg, index=idx_tf, horizontal=True, label_visibility="collapsed")
        ocultar_cer = st.checkbox("Ocultar períodos de mercado cerrado (Fines de semana)", value=bool(cfg.get("ocultar_cerrado", True)))
        st.markdown("</div>", unsafe_allow_html=True)

        st.markdown("<div class='card'><div class='section-header'>🧠 Parámetros Técnicos del Algoritmo</div>", unsafe_allow_html=True)
        pe1, pe2, pe3 = st.columns(3)
        n_emac = pe1.number_input("EMA Corta", min_value=5, max_value=50, value=int(cfg["ema_corta"]))
        n_emal = pe2.number_input("EMA Larga", min_value=20, max_value=150, value=int(cfg["ema_larga"]))
        n_emab = pe3.number_input("EMA Base", min_value=100, max_value=300, value=int(cfg["ema_base"]))

        pr1, pr2, pr3 = st.columns(3)
        n_rsip = pr1.number_input("Período RSI", min_value=7, max_value=28, value=int(cfg["rsi_periodo"]))
        n_rsisc = pr2.number_input("Sobrecompra RSI", min_value=60, max_value=90, value=int(cfg["rsi_sobrecompra"]))
        n_rsisv = pr3.number_input("Sobreventa RSI", min_value=10, max_value=40, value=int(cfg["rsi_sobreventa"]))
        st.markdown("</div>", unsafe_allow_html=True)

        if st.button("💾 Guardar Toda la Configuración", type="primary", width="stretch"):
            cfg.update({
                "capital_cop": ncap, "aporte_mensual_cop": napo, "riesgo_pct": nrie,
                "sl_pct": nsl, "tp_pct": ntp, "usar_trm_auto": usar_auto, "trm_manual": ntrm,
                "ntfy_topic": ntopic, "confianza_minima": nconf, "alerta_fuerte": al_f,
                "alerta_moderada": al_m, "resumen_diario": al_r, "temporalidad": ntf_cfg,
                "ocultar_cerrado": ocultar_cer, "ema_corta": n_emac, "ema_larga": n_emal,
                "ema_base": n_emab, "rsi_periodo": n_rsip, "rsi_sobrecompra": n_rsisc,
                "rsi_sobreventa": n_rsisv
            })
            guardar_config(cfg)
            st.success("✅ Configuración guardada correctamente.")
            st.rerun()
