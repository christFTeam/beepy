import json
import time
from dataclasses import dataclass
from typing import Tuple, Optional

import paho.mqtt.client as mqtt
import streamlit as st

# ===== EMQX Cloud =====
EMQX_HOST = "ud022179.ala.us-east-1.emqxsl.com"
EMQX_TLS_PORT = 8883

DEFAULT_GPS_TOPIC = "demo/gps/device1"
DEFAULT_DEVICE_ID = "device1"


@dataclass
class Cfg:
    username: str
    password: str
    topic: str
    device: str


def build_client(cfg: Cfg) -> mqtt.Client:
    c = mqtt.Client(client_id=f"gps-ui-{cfg.device}", protocol=mqtt.MQTTv311)
    c.tls_set()  # TLS for 8883
    c.username_pw_set(cfg.username, cfg.password)
    return c


def publish_gps(c: mqtt.Client, cfg: Cfg, lat: float, lng: float,
                speed: Optional[float] = None, heading: Optional[float] = None):
    payload = {
        "device": cfg.device,
        "lat": float(lat),
        "lng": float(lng),
        "ts": int(time.time()),
    }
    if speed is not None:
        payload["speed"] = float(speed)
    if heading is not None:
        payload["heading"] = float(heading)

    c.publish(cfg.topic, json.dumps(payload), qos=0, retain=False)
    st.session_state["last_payload"] = payload


# ===== UI =====
st.set_page_config(page_title="GPS MQTT Sender", layout="centered")
st.title("📡 GPS Button Sender → EMQX Cloud")

with st.expander("MQTT Zugangsdaten", expanded=True):
    st.write(f"Broker: `{EMQX_HOST}:{EMQX_TLS_PORT}` (TLS)")
    username = st.text_input("Username (EMQX User)", value="")
    password = st.text_input("Password", value="", type="password")
    topic = st.text_input("GPS Topic", value=DEFAULT_GPS_TOPIC)
    device = st.text_input("Device ID", value=DEFAULT_DEVICE_ID)

cfg = Cfg(
    username=username.strip(),
    password=password,
    topic=topic.strip(),
    device=device.strip(),
)

if "client" not in st.session_state:
    st.session_state["client"] = None
if "connected" not in st.session_state:
    st.session_state["connected"] = False
if "last_payload" not in st.session_state:
    st.session_state["last_payload"] = None

col1, col2 = st.columns(2)

with col1:
    if st.button("Connect"):
        if not cfg.username or not cfg.password:
            st.error("Bitte EMQX Username/Password eintragen.")
        else:
            try:
                c = build_client(cfg)
                c.connect(EMQX_HOST, EMQX_TLS_PORT, keepalive=30)
                c.loop_start()
                st.session_state["client"] = c
                st.session_state["connected"] = True
                st.success("✅ Verbunden")
            except Exception as e:
                st.session_state["connected"] = False
                st.error(f"❌ Connect fehlgeschlagen: {e}")

with col2:
    if st.button("Disconnect"):
        c = st.session_state["client"]
        if c:
            try:
                c.loop_stop()
                c.disconnect()
            except Exception:
                pass
        st.session_state["connected"] = False
        st.info("Getrennt")

st.caption("Status: " + ("✅ connected" if st.session_state["connected"] else "❌ disconnected"))

st.divider()
st.subheader("📍 GPS senden")

presets: dict[str, Tuple[float, float]] = {
    "Berlin – Alexanderplatz": (52.5219, 13.4132),
    "Berlin – Hbf": (52.5251, 13.3694),
    "Berlin – Tempelhofer Feld": (52.4730, 13.4039),
}

c = st.session_state["client"]

cols = st.columns(3)
for i, (name, (lat, lng)) in enumerate(presets.items()):
    with cols[i % 3]:
        if st.button(name):
            if not st.session_state["connected"] or not c:
                st.error("Nicht verbunden. Erst Connect.")
            else:
                publish_gps(c, cfg, lat, lng)
                st.success(f"Gesendet: {lat:.6f}, {lng:.6f}")

st.markdown("**Manuell:**")
lat = st.number_input("Latitude", value=52.52, format="%.6f")
lng = st.number_input("Longitude", value=13.405, format="%.6f")
speed = st.number_input("Speed (optional, 0 = weglassen)", value=0.0, format="%.2f")
heading = st.number_input("Heading (optional, 0 = weglassen)", value=0.0, format="%.1f")

if st.button("Send manuell"):
    if not st.session_state["connected"] or not c:
        st.error("Nicht verbunden. Erst Connect.")
    else:
        sp = None if speed == 0.0 else speed
        hd = None if heading == 0.0 else heading
        publish_gps(c, cfg, lat, lng, speed=sp, heading=hd)
        st.success("✅ Gesendet")

if st.session_state["last_payload"]:
    st.code(json.dumps(st.session_state["last_payload"], indent=2), language="json")
