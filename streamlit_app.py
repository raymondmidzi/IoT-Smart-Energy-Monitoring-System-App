import calendar
import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
import json
import smtplib
import time
import uuid
import paho.mqtt.client as mqtt
import pandas as pd
import plotly.express as px
import streamlit as st

# ============================================================
# PAGE CONFIG & DWIN ROYAL BLUE THEME CSS
# ============================================================
st.set_page_config(
    page_title="IoT Smart Energy Management System",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="collapsed",
)

st.markdown(
    """
<style>
    .stApp {
        background: linear-gradient(135deg, #1b5299 0%, #246bc2 50%, #164480 100%);
        color: #FFFFFF;
    }
    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #154685 0%, #1e60b5 100%);
        border-right: 2px solid #5ca4ff;
    }
    [data-testid="stSidebar"] * {
        color: #FFFFFF !important;
        font-weight: 600;
    }
    [data-testid="stAlert"] * {
        color: #111111 !important;
    }
    .hmi-header {
        background: rgba(16, 52, 102, 0.75);
        border-bottom: 3px solid #66b2ff;
        padding: 15px 25px;
        border-radius: 10px;
        margin-bottom: 20px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 10px;
    }
    .hmi-title {
        font-size: 24px;
        font-weight: 800;
        color: #FFFFFF;
        margin: 0;
        letter-spacing: 0.5px;
    }
    .hmi-subtitle {
        font-size: 13px;
        color: #cce4ff;
        margin-top: 4px;
    }
    .status-badge-online {
        background: rgba(20, 140, 75, 0.95);
        border: 1.5px solid #52ffa8;
        color: #ffffff;
        padding: 6px 14px;
        border-radius: 20px;
        font-weight: 700;
        font-size: 13px;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.25);
    }
    .status-badge-offline {
        background: rgba(165, 42, 42, 0.95);
        border: 1.5px solid #ff8585;
        color: #ffffff;
        padding: 6px 14px;
        border-radius: 20px;
        font-weight: 700;
        font-size: 13px;
        box-shadow: 0 2px 8px rgba(0, 0, 0, 0.25);
        display: inline-block;
    }
    .last-seen-text {
        font-size: 11.5px;
        color: #ffd6d6;
        margin-top: 5px;
        text-align: right;
        font-weight: 600;
    }
    .dwin-panel {
        background: rgba(20, 65, 125, 0.65);
        border: 2px solid #7ab8ff;
        border-radius: 22px;
        padding: 20px;
        margin-bottom: 15px;
        box-shadow: 0 4px 12px rgba(0, 0, 0, 0.25);
    }
    .dwin-subcard {
        background: rgba(15, 52, 105, 0.8);
        border: 1.5px solid #66a3ff;
        border-radius: 14px;
        padding: 14px;
        margin-bottom: 12px;
    }
    .card-label {
        font-size: 16px;
        font-weight: 700;
        color: #ffffff;
        margin-bottom: 6px;
    }
    .card-value-red {
        font-size: 28px;
        font-weight: 800;
        color: #ff6b6b;
    }
    .card-value-cyan {
        font-size: 26px;
        font-weight: 800;
        color: #4dd2ff;
    }
    .card-value-white {
        font-size: 26px;
        font-weight: 800;
        color: #ffffff;
    }
    .card-note {
        font-size: 12px;
        font-style: italic;
        color: #b3d7ff;
        margin-top: 4px;
    }
    .tariff-pill {
        background: rgba(10, 38, 78, 0.85);
        border: 1px solid #66b2ff;
        border-radius: 10px;
        padding: 8px 12px;
        font-size: 13px;
        color: #e6f2ff;
        margin-top: 6px;
    }
    div.stButton > button {
        background-color: #103466 !important;
        color: #ffffff !important;
        border-radius: 14px;
        font-weight: 700;
        font-size: 16px;
        padding: 12px 18px;
        border: 2px solid #66b2ff;
        box-shadow: 0 4px 6px rgba(0, 0, 0, 0.3);
        transition: 0.2s;
    }
    div.stButton > button:hover {
        background-color: #246bc2 !important;
        color: #ffffff !important;
        border-color: #ffffff !important;
    }
    label, .stRadio label, .stToggle label {
        color: #FFFFFF !important;
        font-size: 16px !important;
    }
</style>
""",
    unsafe_allow_html=True,
)

# ============================================================
# MQTT CLOUD CONNECTION & SECURITY PIN
# ============================================================
MQTT_BROKER = "broker.hivemq.com"
MQTT_PORT = 1883
MQTT_WS_PORT = 8000
TOPIC_TELEMETRY = "sems/ray/telemetry"
TOPIC_CONTROL = "sems/ray/control"
TOPIC_TOPUP = "sems/ray/topup"
TOPIC_SETTINGS = "sems/ray/settings"

DEFAULT_ADMIN_PIN = "1234"
LIVE_APP_URL = "https://iot-smart-energy-monitoring-system-app-ll9eogusavugx8scs5x6qj.streamlit.app/"
CAT_TZ = datetime.timezone(datetime.timedelta(hours=2))

# ZETDC Stepped Residential Tariff Bands (Incl. 6% Rural Electrification Agency Levy)
TARIFF_BANDS = [
    {"band": 1, "name": "Band 1 (1–50 units)", "min": 0.0, "max": 50.0, "base_usd": 0.0800, "rate": 0.0848, "zig": "ZiG 2.2371"},
    {"band": 2, "name": "Band 2 (51–100 units)", "min": 50.0, "max": 100.0, "base_usd": 0.0900, "rate": 0.0954, "zig": "ZiG 2.5167"},
    {"band": 3, "name": "Band 3 (101–200 units)", "min": 100.0, "max": 200.0, "base_usd": 0.1600, "rate": 0.1696, "zig": "ZiG 4.4741"},
    {"band": 4, "name": "Band 4 (201–300 units)", "min": 200.0, "max": 300.0, "base_usd": 0.2300, "rate": 0.2438, "zig": "ZiG 6.4316"},
    {"band": 5, "name": "Band 5 (301–400 units)", "min": 300.0, "max": 400.0, "base_usd": 0.2500, "rate": 0.2650, "zig": "ZiG 6.9909"},
    {"band": 6, "name": "Band 6 (401+ units)", "min": 400.0, "max": float("inf"), "base_usd": 0.2600, "rate": 0.2756, "zig": "—"},
]


def compute_stepped_tariff(kwh_used: float):
  """Returns (total_cost, active_band_num, active_rate, band_breakdown_list)."""
  kwh_used = max(0.0, float(kwh_used))
  rem = kwh_used
  total_cost = 0.0
  breakdown = []

  for b in TARIFF_BANDS:
    span = b["max"] - b["min"]
    units_in_band = min(rem, span) if span != float("inf") else rem
    band_cost = units_in_band * b["rate"]
    total_cost += band_cost
    breakdown.append({
        "Consumption Band": b["name"],
        "Price (USD)": f"${b['base_usd']:.4f}",
        "Price incl. 6% REA (USD)": f"${b['rate']:.4f}",
        "Price incl. 6% REA (ZiG)": b["zig"],
        "Units Used (kWh)": round(units_in_band, 3),
        "Block Cost ($)": round(band_cost, 2),
    })
    rem = max(0.0, rem - units_in_band)

  if kwh_used <= 50.0:
    active_band, active_rate = 1, 0.0848
  elif kwh_used <= 100.0:
    active_band, active_rate = 2, 0.0954
  elif kwh_used <= 200.0:
    active_band, active_rate = 3, 0.1696
  elif kwh_used <= 300.0:
    active_band, active_rate = 4, 0.2438
  elif kwh_used <= 400.0:
    active_band, active_rate = 5, 0.2650
  else:
    active_band, active_rate = 6, 0.2756

  return round(total_cost, 2), active_band, active_rate, breakdown


def _load_default_email_config():
  """Loads optional SMTP credentials from st.secrets if configured."""
  cfg = {
      "enabled": False,
      "smtp_server": "smtp.gmail.com",
      "smtp_port": 465,
      "sender_email": "",
      "app_password": "",
      "recipient_email": "",
      "sent_for_month": "",
      "last_status": "Not yet sent",
  }
  try:
    if "email" in st.secrets:
      sec = st.secrets["email"]
      cfg["sender_email"] = sec.get("sender_email", "")
      cfg["app_password"] = sec.get("app_password", "")
      cfg["recipient_email"] = sec.get("recipient_email", "")
      cfg["smtp_server"] = sec.get("smtp_server", "smtp.gmail.com")
      cfg["smtp_port"] = int(sec.get("smtp_port", 465))
      if cfg["sender_email"] and cfg["app_password"] and cfg["recipient_email"]:
        cfg["enabled"] = True
  except Exception:
    pass
  return cfg


@st.cache_resource
def get_shared_state():
  return {
      "admin_pin": DEFAULT_ADMIN_PIN,
      "telemetry": {
          "voltage": 0.00,
          "current": 0.00,
          "power": 0.00,
          "frequency": 0.00,
          "pf": 0.00,
          "apparent": 0.00,
          "reactive": 0.00,
          "phase": 0.000,
          "kwh": 0.00,
          "units": 100.00,
          "days": 24,
          "credit": 9.01,
          "cost": 0.00,
          "band": 1,
          "rate": 0.0848,
          "sec": 0,
          "ref": 0,
          "lit": 0,
          "wh": 0,
          "ac": 0,
          "manual": 0,
      },
      "history": [],
      "daily_kwh": {},
      "last_kwh": None,
      "billing_month": datetime.datetime.now(tz=CAT_TZ).strftime("%Y-%m"),
      "email_cfg": _load_default_email_config(),
      "locks": {},
      "last_seen": 0.0,
      "packet_count": 0,
      "mqtt_connected": False,
      "mqtt_status_msg": "Connecting to HiveMQ...",
      "last_reconnect_attempt": 0.0,
      "toggle_ws": True,
  }


shared_state = get_shared_state()


def send_monthly_statement_email(reason: str = "Scheduled Pre-Reset Monthly Statement"):
  """Sends a formatted HTML + CSV energy consumption & cost report via SMTP."""
  cfg = shared_state["email_cfg"]
  sender = cfg.get("sender_email", "").strip()
  password = cfg.get("app_password", "").strip()
  recipient = cfg.get("recipient_email", "").strip()
  smtp_server = cfg.get("smtp_server", "smtp.gmail.com").strip()
  smtp_port = int(cfg.get("smtp_port", 465))

  if not sender or not password or not recipient:
    msg_err = "Missing Sender Email, App Password, or Recipient Email."
    cfg["last_status"] = f"Failed: {msg_err}"
    return False, msg_err

  now_cat = datetime.datetime.now(tz=CAT_TZ)
  month_label = now_cat.strftime("%B %Y")
  data = shared_state["telemetry"]
  kwh_used = float(data.get("kwh", 0.0))
  units_rem = float(data.get("units", 0.0))
  stepped_cost, active_band, active_rate, breakdown = compute_stepped_tariff(kwh_used)
  cost_val = float(data.get("cost", stepped_cost))
  credit_val = float(data.get("credit", 0.0))

  band_rows_html = ""
  for row in breakdown:
    band_rows_html += (
        f"<tr>"
        f"<td style='padding:8px; border:1px solid #cbd5e1;'>{row['Consumption Band']}</td>"
        f"<td style='padding:8px; border:1px solid #cbd5e1;'>{row['Price (USD)']}</td>"
        f"<td style='padding:8px; border:1px solid #cbd5e1;'>{row['Price incl. 6% REA (USD)']} ({row['Price incl. 6% REA (ZiG)']})</td>"
        f"<td style='padding:8px; border:1px solid #cbd5e1;'>{row['Units Used (kWh)']:.3f} kWh</td>"
        f"<td style='padding:8px; border:1px solid #cbd5e1;'><b>${row['Block Cost ($)']:.2f}</b></td>"
        f"</tr>"
    )

  daily_map = shared_state.get("daily_kwh", {})
  daily_rows_html = ""
  csv_lines = ["Date,Consumed_kWh"]
  if daily_map:
    for d_str in sorted(daily_map.keys()):
      d_kwh = float(daily_map[d_str])
      daily_rows_html += (
          f"<tr>"
          f"<td style='padding:6px 8px; border:1px solid #cbd5e1;'>{d_str}</td>"
          f"<td style='padding:6px 8px; border:1px solid #cbd5e1;'>{d_kwh:.3f} kWh</td>"
          f"</tr>"
      )
      csv_lines.append(f"{d_str},{d_kwh:.4f}")
  else:
    today_str = now_cat.strftime("%Y-%m-%d")
    daily_rows_html = (
        f"<tr>"
        f"<td style='padding:6px 8px; border:1px solid #cbd5e1;'>{today_str} (Cycle Total)</td>"
        f"<td style='padding:6px 8px; border:1px solid #cbd5e1;'>{kwh_used:.3f} kWh</td>"
        f"</tr>"
    )
    csv_lines.append(f"{today_str},{kwh_used:.4f}")

  html_body = f"""
  <html>
  <body style="font-family: Arial, sans-serif; color: #1e293b; background-color: #f8fafc; padding: 20px;">
    <div style="max-width: 680px; margin: auto; background: #ffffff; border-radius: 12px; border: 1px solid #cbd5e1; overflow: hidden;">
      <div style="background: #1b5299; color: #ffffff; padding: 20px 24px;">
        <h2 style="margin: 0; font-size: 20px;">⚡ IoT Smart Energy Management System</h2>
        <p style="margin: 6px 0 0 0; font-size: 13px; color: #dbeafe;">
          Monthly Consumption &amp; Stepped Tariff Statement — {month_label}
        </p>
      </div>
      <div style="padding: 24px;">
        <p style="font-size: 13px; color: #475569; margin-top: 0;">
          <b>Trigger:</b> {reason}<br/>
          <b>Generated:</b> {now_cat.strftime('%d %b %Y, %H:%M:%S CAT (UTC+2)')}
        </p>

        <table style="width: 100%; border-collapse: collapse; margin: 16px 0;">
          <tr>
            <td style="padding: 12px; background: #eff6ff; border: 1px solid #bfdbfe; width: 50%;">
              <div style="font-size: 12px; color: #1e40af;">TOTAL MONTHLY CONSUMPTION</div>
              <div style="font-size: 22px; font-weight: bold; color: #0f172a;">{kwh_used:.3f} kWh</div>
            </td>
            <td style="padding: 12px; background: #fef2f2; border: 1px solid #fecaca; width: 50%;">
              <div style="font-size: 12px; color: #991b1b;">TOTAL STEPPED TARIFF COST</div>
              <div style="font-size: 22px; font-weight: bold; color: #dc2626;">${cost_val:.2f}</div>
            </td>
          </tr>
          <tr>
            <td style="padding: 12px; background: #f8fafc; border: 1px solid #cbd5e1;">
              <div style="font-size: 12px; color: #475569;">REMAINING PREPAID UNITS</div>
              <div style="font-size: 18px; font-weight: bold; color: #0f172a;">{units_rem:.2f} kWh</div>
            </td>
            <td style="padding: 12px; background: #f8fafc; border: 1px solid #cbd5e1;">
              <div style="font-size: 12px; color: #475569;">REMAINING CREDIT / ACTIVE BAND</div>
              <div style="font-size: 18px; font-weight: bold; color: #0f172a;">${credit_val:.2f} (Band {active_band} @ ${active_rate:.4f}/kWh)</div>
            </td>
          </tr>
        </table>

        <h3 style="color: #1b5299; font-size: 15px; margin-top: 20px;">🧾 ZETDC Stepped Tariff Breakdown (Incl. 6% REA)</h3>
        <table style="width: 100%; border-collapse: collapse; font-size: 13px;">
          <thead>
            <tr style="background: #1b5299; color: #ffffff;">
              <th style="padding: 8px; text-align: left; border: 1px solid #1b5299;">Consumption Band</th>
              <th style="padding: 8px; text-align: left; border: 1px solid #1b5299;">Price (USD)</th>
              <th style="padding: 8px; text-align: left; border: 1px solid #1b5299;">Incl. 6% REA</th>
              <th style="padding: 8px; text-align: left; border: 1px solid #1b5299;">Units Used</th>
              <th style="padding: 8px; text-align: left; border: 1px solid #1b5299;">Cost</th>
            </tr>
          </thead>
          <tbody>
            {band_rows_html}
          </tbody>
        </table>

        <h3 style="color: #1b5299; font-size: 15px; margin-top: 20px;">📈 Daily Consumption Trend Log</h3>
        <table style="width: 100%; border-collapse: collapse; font-size: 13px;">
          <thead>
            <tr style="background: #334155; color: #ffffff;">
              <th style="padding: 6px 8px; text-align: left; border: 1px solid #334155;">Date (CAT)</th>
              <th style="padding: 6px 8px; text-align: left; border: 1px solid #334155;">Energy Consumed (kWh)</th>
            </tr>
          </thead>
          <tbody>
            {daily_rows_html}
          </tbody>
        </table>

        <p style="font-size: 12px; color: #64748b; margin-top: 20px;">
          Note: Your monthly consumption counter automatically resets to 0.000 kWh (Band 1 @ $0.0848/kWh) at 00:00 CAT on the 1st of the new month while preserving your remaining prepaid kWh balance ({units_rem:.2f} kWh).
        </p>
      </div>
    </div>
  </body>
  </html>
  """

  try:
    msg = MIMEMultipart("mixed")
    msg["Subject"] = f"SEMS Monthly Energy Statement ({month_label}) - {kwh_used:.2f} kWh / ${cost_val:.2f}"
    msg["From"] = sender
    msg["To"] = recipient

    msg.attach(MIMEText(html_body, "html"))

    csv_attachment = MIMEText("\n".join(csv_lines), "csv")
    csv_attachment.add_header(
        "Content-Disposition",
        "attachment",
        filename=f"SEMS_Consumption_{now_cat.strftime('%Y_%m')}.csv",
    )
    msg.attach(csv_attachment)

    last_exc = None
    for port_try in ([587, 465] if smtp_port in (465, 587) else [smtp_port]):
      try:
        if port_try == 587:
          with smtplib.SMTP(smtp_server, 587, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(sender, password.replace(" ", ""))
            server.sendmail(sender, [recipient], msg.as_string())
        else:
          with smtplib.SMTP_SSL(smtp_server, port_try, timeout=15) as server:
            server.login(sender, password.replace(" ", ""))
            server.sendmail(sender, [recipient], msg.as_string())
        last_exc = None
        break
      except Exception as attempt_err:
        last_exc = attempt_err

    if last_exc is not None:
      raise last_exc

    ts_str = now_cat.strftime("%d %b %Y, %H:%M:%S CAT")
    cfg["last_status"] = f"Sent ({ts_str})"
    return True, f"Monthly statement emailed to {recipient}!"
  except smtplib.SMTPAuthenticationError:
    err_hint = "Gmail rejected login — use a 16-letter Google App Password (myaccount.google.com/apppasswords), not your normal Gmail password."
    cfg["last_status"] = f"Error: {err_hint}"
    return False, err_hint
  except Exception as exc:
    cfg["last_status"] = f"Error: {exc}"
    return False, str(exc)


def check_pre_reset_email_schedule():
  """Automatically sends the monthly email report on the last day of the month from 23:00 CAT before midnight reset."""
  cfg = shared_state["email_cfg"]
  if not cfg.get("enabled", False):
    return

  now_cat = datetime.datetime.now(tz=CAT_TZ)
  ym_key = now_cat.strftime("%Y-%m")
  if cfg.get("sent_for_month") == ym_key:
    return

  last_day_of_month = calendar.monthrange(now_cat.year, now_cat.month)[1]
  if now_cat.day == last_day_of_month and now_cat.hour >= 23:
    ok, _ = send_monthly_statement_email(
        reason="Automatic End-of-Month Report (1 Hour Before Midnight Reset)"
    )
    if ok:
      cfg["sent_for_month"] = ym_key


def lock_keys(keys, duration=2.5):
  expiry = time.time() + duration
  for k in keys:
    shared_state["locks"][k] = expiry


def on_connect(client, userdata, flags, rc, properties=None):
  if rc == 0:
    shared_state["mqtt_connected"] = True
    shared_state["mqtt_status_msg"] = "Broker Connected"
    client.subscribe(TOPIC_TELEMETRY)
  else:
    shared_state["mqtt_connected"] = False
    shared_state["mqtt_status_msg"] = f"Broker rc={rc}"


def on_disconnect(client, userdata, rc, properties=None):
  shared_state["mqtt_connected"] = False
  shared_state["mqtt_status_msg"] = "Broker Reconnecting..."


def on_message(client, userdata, msg):
  try:
    payload = json.loads(msg.payload.decode())
    now = time.time()
    shared_state["last_seen"] = now
    shared_state["packet_count"] += 1
    for k, v in payload.items():
      if shared_state["locks"].get(k, 0) > now:
        continue
      shared_state["telemetry"][k] = v

    local_dt = datetime.datetime.fromtimestamp(now, tz=CAT_TZ)
    kw_val = round(float(shared_state["telemetry"].get("power", 0.0)) / 1000.0, 3)
    v_val = round(float(shared_state["telemetry"].get("voltage", 0.0)), 2)
    i_val = round(float(shared_state["telemetry"].get("current", 0.0)), 2)
    kwh_total = float(shared_state["telemetry"].get("kwh", 0.0))

    hist = shared_state["history"]
    hist.append({
        "Time": local_dt.strftime("%H:%M:%S"),
        "Power (kW)": kw_val,
        "Voltage (V)": v_val,
        "Current (A)": i_val,
    })
    if len(hist) > 720:
      del hist[:-720]

    current_ym_str = local_dt.strftime("%Y-%m")
    if shared_state.get("billing_month") != current_ym_str:
      prev_ym = shared_state.get("billing_month", "")
      if prev_ym:
        shared_state["pending_rollover_email_ym"] = prev_ym
      shared_state["billing_month"] = current_ym_str
      shared_state["daily_kwh"] = {}
      shared_state["last_kwh"] = kwh_total

    day_key = local_dt.strftime("%Y-%m-%d")
    prev_kwh = shared_state["last_kwh"]
    if prev_kwh is not None and kwh_total >= prev_kwh:
      delta_kwh = kwh_total - prev_kwh
      shared_state["daily_kwh"][day_key] = (
          shared_state["daily_kwh"].get(day_key, 0.0) + delta_kwh
      )
    elif day_key not in shared_state["daily_kwh"]:
      shared_state["daily_kwh"][day_key] = round(kwh_total, 4)
    shared_state["last_kwh"] = kwh_total
  except Exception:
    pass


def _build_mqtt_client(use_websockets: bool = False):
  unique_id = f"SEMS-Web-{uuid.uuid4().hex[:8]}"
  transport_mode = "websockets" if use_websockets else "tcp"
  port_num = MQTT_WS_PORT if use_websockets else MQTT_PORT
  if hasattr(mqtt, "CallbackAPIVersion"):
    c = mqtt.Client(
        callback_api_version=mqtt.CallbackAPIVersion.VERSION1,
        client_id=unique_id,
        transport=transport_mode,
    )
  else:
    c = mqtt.Client(client_id=unique_id, transport=transport_mode)
  if use_websockets:
    c.ws_set_options(path="/mqtt")
  c.on_connect = on_connect
  c.on_disconnect = on_disconnect
  c.on_message = on_message
  c.reconnect_delay_set(min_delay=1, max_delay=5)
  c.connect_async(MQTT_BROKER, port_num, 60)
  c.loop_start()
  return c


@st.cache_resource
def init_mqtt():
  try:
    return _build_mqtt_client(use_websockets=False)
  except Exception:
    return _build_mqtt_client(use_websockets=True)


mqtt_client = init_mqtt()

if "settings_unlocked" not in st.session_state:
  st.session_state["settings_unlocked"] = False

# ============================================================
# LEFT SIDEBAR MENU
# ============================================================
with st.sidebar:
  st.markdown(
      "<div style='text-align:center; font-size: 64px;'>🏠</div>",
      unsafe_allow_html=True,
  )
  st.markdown("---")
  page = st.radio(
      "Navigation",
      [
          "🏠 Home",
          "⚡ Live Data",
          "📊 Consumption",
          "🎛️ Load Control",
          "⚙️ Settings",
          "ℹ️ About",
      ],
      label_visibility="collapsed",
  )
  st.markdown("---")
  auto_refresh = st.checkbox("Live Sync (2s)", value=True)


# ============================================================
# LIVE CONTENT FRAGMENT (Header Badge + Active Page)
# ============================================================
@st.fragment(run_every=2 if auto_refresh else None)
def render_active_page(active_page):
  global mqtt_client
  now_ts = time.time()
  if not shared_state.get("mqtt_connected", False):
    if now_ts - shared_state.get("last_reconnect_attempt", 0.0) >= 10.0:
      shared_state["last_reconnect_attempt"] = now_ts
      use_ws = shared_state.get("toggle_ws", True)
      shared_state["toggle_ws"] = not use_ws
      try:
        mqtt_client.loop_stop()
        mqtt_client = _build_mqtt_client(use_websockets=use_ws)
      except Exception:
        pass
  else:
    mqtt_client.subscribe(TOPIC_TELEMETRY)

  check_pre_reset_email_schedule()

  pending_ym = shared_state.pop("pending_rollover_email_ym", None)
  if pending_ym:
    cfg = shared_state["email_cfg"]
    if cfg.get("enabled") and cfg.get("sent_for_month") != pending_ym:
      ok, _ = send_monthly_statement_email(
          reason=f"Automatic Month-End Rollover Statement ({pending_ym})"
      )
      if ok:
        cfg["sent_for_month"] = pending_ym

  data = shared_state["telemetry"]
  manual_active = int(data.get("manual", 0)) == 1

  kwh_used = float(data.get("kwh", 0.0))
  stepped_cost, active_band, active_rate, tariff_breakdown = compute_stepped_tariff(kwh_used)
  cost_display = float(data.get("cost", stepped_cost))
  band_display = int(data.get("band", active_band))
  rate_display = float(data.get("rate", active_rate))

  last_seen = shared_state.get("last_seen", 0.0)
  pkt_count = shared_state.get("packet_count", 0)
  is_online = (last_seen > 0.0) and ((time.time() - last_seen) <= 12.0)
  broker_note = shared_state.get("mqtt_status_msg", "")

  if is_online:
    status_html = (
        '<div style="text-align: right;">'
        '<span class="status-badge-online">🟢 ESP32 ONLINE</span>'
        f'<div class="last-seen-text" style="color:#bbf7d0;">{broker_note} • Packets Rx: {pkt_count}</div>'
        '</div>'
    )
  elif last_seen > 0.0:
    last_seen_dt = datetime.datetime.fromtimestamp(last_seen, tz=CAT_TZ)
    last_seen_str = last_seen_dt.strftime("%d %b %Y, %H:%M:%S CAT")
    status_html = (
        '<div style="text-align: right;">'
        '<span class="status-badge-offline">🔴 ESP32 OFFLINE</span>'
        f'<div class="last-seen-text">Last seen: {last_seen_str} ({broker_note})</div>'
        '</div>'
    )
  else:
    status_html = (
        '<div style="text-align: right;">'
        '<span class="status-badge-offline">🔴 ESP32 OFFLINE</span>'
        f'<div class="last-seen-text">Last seen: Never ({broker_note} • Packets Rx: {pkt_count})</div>'
        '</div>'
    )

  st.markdown(
      f"""
      <div class="hmi-header">
          <div>
              <div class="hmi-title">IoT SMART ENERGY MANAGEMENT SYSTEM</div>
              <div class="hmi-subtitle">Real-time Monitoring | Load Management | Stepped Tariff Billing</div>
          </div>
          <div>{status_html}</div>
      </div>
      """,
      unsafe_allow_html=True,
  )

  # ----------------------------------------------------------
  # PAGE 1: HOME
  # ----------------------------------------------------------
  if active_page == "🏠 Home":
    col_left, col_right = st.columns([1.05, 1.35])

    with col_left:
      st.markdown('<div class="dwin-panel">', unsafe_allow_html=True)
      st.markdown("### 👆 Quick Controls")

      if st.button(
          "🟢 Turn All ON",
          key="btn_all_on",
          disabled=not manual_active,
          use_container_width=True,
      ):
        devices = ["sec", "ref", "lit", "wh", "ac"]
        lock_keys(devices, 2.5)
        for dev in devices:
          shared_state["telemetry"][dev] = 1
          mqtt_client.publish(TOPIC_CONTROL, f"{dev}:1")
        st.toast("Sent: Turn All ON")

      st.write("")

      if st.button(
          "🔴 Turn All OFF",
          key="btn_all_off",
          disabled=not manual_active,
          use_container_width=True,
      ):
        devices = ["sec", "ref", "lit", "wh", "ac"]
        lock_keys(devices, 2.5)
        for dev in devices:
          shared_state["telemetry"][dev] = 0
          mqtt_client.publish(TOPIC_CONTROL, f"{dev}:0")
        st.toast("Sent: Turn All OFF")

      st.write("")

      btn_label = (
          "🖐️ Manual Control: ON"
          if manual_active
          else "🤖 Manual Control: OFF (Auto Mode)"
      )
      if st.button(btn_label, key="btn_home_manual", use_container_width=True):
        new_manual = 0 if manual_active else 1
        lock_keys(["manual"], 2.5)
        shared_state["telemetry"]["manual"] = new_manual
        mqtt_client.publish(TOPIC_SETTINGS, f"manual:{new_manual}")

      if not manual_active:
        st.caption(
            "🔒 Enable Manual Control to use Turn All ON / OFF."
        )

      st.markdown("</div>", unsafe_allow_html=True)

    with col_right:
      st.markdown('<div class="dwin-panel">', unsafe_allow_html=True)
      st.markdown("### 💵 Prepaid Credit & Stepped Tariff")

      r1_c1, r1_c2 = st.columns(2)
      with r1_c1:
        st.markdown(
            f"""
            <div class="dwin-subcard">
                <div class="card-label">⚡ Units</div>
                <div class="card-value-red">{data['units']:.2f}</div>
                <div class="card-note">Available kWh</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

      with r1_c2:
        days_display = min(int(round(float(data.get("days", 24)))), 999)
        st.markdown(
            f"""
            <div class="dwin-subcard">
                <div class="card-label">📅 Days</div>
                <div class="card-value-red">{days_display}</div>
                <div class="card-note">Estimate Remaining</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

      r2_c1, r2_c2 = st.columns(2)
      with r2_c1:
        total_purchased = float(data["units"]) + kwh_used
        purchased_val, _, _, _ = compute_stepped_tariff(total_purchased)
        credit_val = float(data.get("credit", max(0.0, purchased_val - cost_display)))
        st.markdown(
            f"""
            <div class="dwin-subcard">
                <div class="card-label">🪙 Credit</div>
                <div class="card-value-red">${credit_val:.2f}</div>
                <div class="card-note">Remaining Value (Stepped)</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

      with r2_c2:
        st.markdown(
            f"""
            <div class="dwin-subcard">
                <div class="card-label">💰 Cost</div>
                <div class="card-value-red">${cost_display:.2f}</div>
                <div class="card-note">Active: Band {band_display} (${rate_display:.4f}/kWh)</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

      active_cycle_label = datetime.datetime.now(tz=CAT_TZ).strftime("%b %Y")
      email_cfg = shared_state["email_cfg"]
      email_badge = (
          f"📧 Auto-Email: ON ({email_cfg['recipient_email']})"
          if email_cfg.get("enabled")
          else "📧 Auto-Email: Configure in Settings"
      )
      st.markdown(
          f"""
          <div class="tariff-pill">
              📊 <b>Stepped Tariff Tier:</b> Band {band_display} (${rate_display:.4f}/kWh incl. 6% REA) &nbsp;|&nbsp;
              <b>{active_cycle_label} Usage:</b> {kwh_used:.3f} kWh &nbsp;|&nbsp; {email_badge}
          </div>
          """,
          unsafe_allow_html=True,
      )

      st.markdown("</div>", unsafe_allow_html=True)

  # ----------------------------------------------------------
  # PAGE 2: LIVE DATA
  # ----------------------------------------------------------
  elif active_page == "⚡ Live Data":
    st.markdown('<div class="dwin-panel">', unsafe_allow_html=True)

    kw_power = data["power"] / 1000.0
    kva_power = data.get("apparent", data["power"] * 1.05) / 1000.0
    kvar_power = data.get("reactive", data["power"] * 0.30) / 1000.0

    c1, c2, c3, c4 = st.columns(4)
    with c1:
      st.markdown(
          f"""
          <div class="dwin-subcard">
              <div class="card-label">🟣 Voltage</div>
              <div class="card-value-red">{data['voltage']:.2f} V</div>
          </div>
          """,
          unsafe_allow_html=True,
      )
    with c2:
      st.markdown(
          f"""
          <div class="dwin-subcard">
              <div class="card-label">🔵 Current</div>
              <div class="card-value-cyan">{data['current']:.2f} A</div>
          </div>
          """,
          unsafe_allow_html=True,
      )
    with c3:
      st.markdown(
          f"""
          <div class="dwin-subcard">
              <div class="card-label">🟢 True Power</div>
              <div class="card-value-white">{kw_power:.3f} kW</div>
          </div>
          """,
          unsafe_allow_html=True,
      )
    with c4:
      st.markdown(
          f"""
          <div class="dwin-subcard">
              <div class="card-label">〰️ Frequency</div>
              <div class="card-value-cyan">{float(data.get('frequency', 0.0)):.2f} Hz</div>
          </div>
          """,
          unsafe_allow_html=True,
      )

    c5, c6, c7, c8 = st.columns(4)
    with c5:
      st.markdown(
          f"""
          <div class="dwin-subcard">
              <div class="card-label">PF Power Factor</div>
              <div class="card-value-white">{data.get('pf', 0.95):.2f}</div>
          </div>
          """,
          unsafe_allow_html=True,
      )
    with c6:
      st.markdown(
          f"""
          <div class="dwin-subcard">
              <div class="card-label">VA Apparent Power</div>
              <div class="card-value-white">{kva_power:.2f} kVA</div>
          </div>
          """,
          unsafe_allow_html=True,
      )
    with c7:
      st.markdown(
          f"""
          <div class="dwin-subcard">
              <div class="card-label">⚡ Reactive Power</div>
              <div class="card-value-red">{kvar_power:.2f} kVAr</div>
          </div>
          """,
          unsafe_allow_html=True,
      )
    with c8:
      st.markdown(
          f"""
          <div class="dwin-subcard">
              <div class="card-label">Φ Phase Angle</div>
              <div class="card-value-cyan">{data.get('phase', 5.807):.3f}</div>
          </div>
          """,
          unsafe_allow_html=True,
      )

    st.markdown("</div>", unsafe_allow_html=True)

  # ----------------------------------------------------------
  # PAGE 3: CONSUMPTION & STEPPED TARIFF BREAKDOWN
  # ----------------------------------------------------------
  elif active_page == "📊 Consumption":
    st.markdown('<div class="dwin-panel">', unsafe_allow_html=True)

    h_col, tab_col = st.columns([1.2, 1])
    with h_col:
      st.markdown("### 📊 Energy Consumption Trend")
    with tab_col:
      period = st.radio(
          "Period",
          ["Day", "Week", "Month"],
          horizontal=True,
          key="cons_period",
          label_visibility="collapsed",
      )

    hist = shared_state.get("history", [])
    now_cat = datetime.datetime.now(tz=CAT_TZ)

    if period == "Day":
      if hist:
        df = pd.DataFrame(hist)
      else:
        df = pd.DataFrame({
            "Time": [now_cat.strftime("%H:%M:%S")],
            "Power (kW)": [round(data["power"] / 1000.0, 3)],
        })
      fig = px.area(
          df,
          x="Time",
          y="Power (kW)",
          title="Live Daily Load Curve (Measured kW)",
          color_discrete_sequence=["#ff4b4b"],
      )
      fig.update_traces(
          line=dict(color="#ff4b4b", width=2.5),
          fillcolor="rgba(255, 75, 75, 0.35)",
      )
      fig.update_yaxes(rangemode="tozero")
    elif period == "Week":
      days_list = [now_cat - datetime.timedelta(days=i) for i in range(6, -1, -1)]
      daily_map = shared_state.get("daily_kwh", {})
      today_str = now_cat.strftime("%Y-%m-%d")
      df = pd.DataFrame({
          "Day": [d.strftime("%a %d") for d in days_list],
          "Energy (kWh)": [
              round(
                  daily_map.get(
                      d.strftime("%Y-%m-%d"),
                      data["kwh"] if d.strftime("%Y-%m-%d") == today_str else 0.0,
                  ),
                  4,
              )
              for d in days_list
          ],
      })
      fig = px.bar(
          df,
          x="Day",
          y="Energy (kWh)",
          title="Weekly Measured Consumption (kWh)",
          color_discrete_sequence=["#ff4b4b"],
      )
      fig.update_traces(marker_line_color="#ff8585", marker_line_width=1.5)
      fig.update_yaxes(rangemode="tozero")
    else:
      daily_map = shared_state.get("daily_kwh", {})
      total_measured = max(sum(daily_map.values()), float(data.get("kwh", 0.0)))
      curr_week_idx = min((now_cat.day - 1) // 7, 3)
      week_vals = [0.0, 0.0, 0.0, 0.0]
      week_vals[curr_week_idx] = round(total_measured, 4)
      df = pd.DataFrame({
          "Week": ["Week 1", "Week 2", "Week 3", "Week 4"],
          "Energy (kWh)": week_vals,
      })
      fig = px.line(
          df,
          x="Week",
          y="Energy (kWh)",
          markers=True,
          title="Monthly Measured Trend (kWh)",
          color_discrete_sequence=["#ff4b4b"],
      )
      fig.update_traces(
          line=dict(color="#ff4b4b", width=3),
          marker=dict(color="#ff4b4b", size=9),
      )
      fig.update_yaxes(rangemode="tozero")

    fig.update_layout(
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font_color="#0f172a",
        title_font_color="#0f172a",
        xaxis=dict(
            gridcolor="#e2e8f0",
            linecolor="#cbd5e1",
            tickfont=dict(color="#1e293b"),
            title_font=dict(color="#0f172a"),
        ),
        yaxis=dict(
            gridcolor="#e2e8f0",
            linecolor="#cbd5e1",
            tickfont=dict(color="#1e293b"),
            title_font=dict(color="#0f172a"),
        ),
    )
    st.plotly_chart(fig, key=f"chart_{period}", use_container_width=True)
    st.caption(
        f"📡 Live telemetry samples recorded: {len(hist)} | Total metered energy: {kwh_used:.3f} kWh"
    )

    st.markdown("---")
    st.markdown("#### 🧾 Stepped Residential Tariff Breakdown (ZETDC Inclining Block)")
    st.dataframe(
        pd.DataFrame(tariff_breakdown),
        use_container_width=True,
        hide_index=True,
    )
    st.markdown("</div>", unsafe_allow_html=True)

  # ----------------------------------------------------------
  # PAGE 4: LOAD CONTROL
  # ----------------------------------------------------------
  elif active_page == "🎛️ Load Control":
    st.markdown('<div class="dwin-panel">', unsafe_allow_html=True)
    st.markdown("### 🔌 Load Status...")
    st.markdown("---")

    if not manual_active:
      st.warning(
          "🔒 Manual Control is OFF (Automatic Mode Active): Individual load"
          " switches are locked while tiered auto-shedding manages loads (Air"
          " Con < 100 | Water Heater < 80 | Lighting < 40 | Fridge < 20). Turn"
          " Manual Control ON in Settings or Home to switch loads manually."
      )

    loads = [
        ("🛡️ Security System", "sec"),
        ("🧊 Refrigerator", "ref"),
        ("💡 Lighting", "lit"),
        ("🚿 Water Heater", "wh"),
        ("❄️ Air Conditioner", "ac"),
    ]

    for label, key in loads:
      c_lbl, c_sw = st.columns([3, 1])
      with c_lbl:
        st.markdown(f"#### {label}")
      with c_sw:
        current_val = int(data.get(key, 0)) == 1
        widget_key = f"sw_{key}_{int(current_val)}_{int(manual_active)}"

        def make_on_change(dev_key, prev_val):
          def _cb():
            new_state = not prev_val
            lock_keys([dev_key], 2.5)
            shared_state["telemetry"][dev_key] = 1 if new_state else 0
            mqtt_client.publish(
                TOPIC_CONTROL, f"{dev_key}:{1 if new_state else 0}"
            )

          return _cb

        st.toggle(
            "ON / OFF",
            value=current_val,
            key=widget_key,
            disabled=not manual_active,
            on_change=make_on_change(key, current_val),
            label_visibility="collapsed",
        )
      st.markdown(
          "<hr style='margin: 6px 0; border-color: rgba(255,255,255,0.25);'>",
          unsafe_allow_html=True,
      )

    st.markdown("</div>", unsafe_allow_html=True)

  # ----------------------------------------------------------
  # PAGE 5: SETTINGS (PIN-PROTECTED)
  # ----------------------------------------------------------
  elif active_page == "⚙️ Settings":
    st.markdown('<div class="dwin-panel">', unsafe_allow_html=True)

    if not st.session_state["settings_unlocked"]:
      st.markdown("### 🔐 Admin Authentication Required")
      st.caption(
          "Enter the meter PIN to access Manual Control override, Prepaid Token"
          " Top-up, and Automated Monthly Email Reporting."
      )
      pin_col, btn_col = st.columns([2, 1])
      with pin_col:
        entered_pin = st.text_input(
            "Admin PIN",
            type="password",
            max_chars=8,
            placeholder="Enter Admin PIN",
            key="pin_input_box",
            label_visibility="collapsed",
        )
      with btn_col:
        if st.button("🔓 Unlock Settings", key="btn_unlock_pin", use_container_width=True):
          if entered_pin == shared_state["admin_pin"]:
            st.session_state["settings_unlocked"] = True
            st.rerun()
          else:
            st.error("❌ Incorrect PIN. Please try again.")
    else:
      top_s_col, lock_s_col = st.columns([3, 1])
      with lock_s_col:
        if st.button("🔒 Lock Settings", key="btn_lock_settings", use_container_width=True):
          st.session_state["settings_unlocked"] = False
          st.rerun()

      s1_lbl, s1_ctrl = st.columns([2, 1])
      with s1_lbl:
        st.markdown("### Manual Control")
        st.caption(
            "ON = Manual switching enabled | OFF = Automatic tiered load shedding"
            " active (manual switching locked)"
        )
      with s1_ctrl:
        manual_key = f"manual_sw_{int(manual_active)}"

        def make_manual_cb(prev_m):
          def _cb():
            new_m = not prev_m
            lock_keys(["manual"], 2.5)
            shared_state["telemetry"]["manual"] = 1 if new_m else 0
            mqtt_client.publish(TOPIC_SETTINGS, f"manual:{1 if new_m else 0}")

          return _cb

        st.toggle(
            "Manual Control",
            value=manual_active,
            key=manual_key,
            on_change=make_manual_cb(manual_active),
            label_visibility="collapsed",
        )

      st.markdown(
          "<hr style='border-color: rgba(255,255,255,0.35);'>",
          unsafe_allow_html=True,
      )

      s2_lbl, s2_ctrl = st.columns([2, 1])
      with s2_lbl:
        st.markdown("### Top-up Units")
        st.caption("Enter prepaid token units (kWh) to credit the meter")
      with s2_ctrl:
        topup_units = st.number_input(
            "Units",
            min_value=1.0,
            max_value=5000.0,
            value=10.0,
            key="topup_num_input",
            label_visibility="collapsed",
        )
        if st.button(
            "⌨️ Credit Units", key="btn_credit_units", use_container_width=True
        ):
          mqtt_client.publish(TOPIC_TOPUP, str(topup_units))
          st.success(f"Credited {topup_units:.2f} units!")

      st.markdown(
          "<hr style='border-color: rgba(255,255,255,0.35);'>",
          unsafe_allow_html=True,
      )

      # --- AUTOMATED PRE-RESET MONTHLY EMAIL REPORTING ---
      email_cfg = shared_state["email_cfg"]
      em_lbl, em_ctrl = st.columns([1.4, 1.6])
      with em_lbl:
        st.markdown("### 📧 Monthly Email Statement (Before Auto-Reset)")
        st.caption(
            "Automatically emails your full consumption trends, ZETDC stepped"
            " tariff cost breakdown, and CSV log at 23:00 CAT on the last day of"
            " every month (1 hour before the midnight auto-reset), as well as"
            " before any manual month reset."
        )
        st.caption(f"📬 Delivery Status: **{email_cfg.get('last_status', 'Not yet sent')}**")

      with em_ctrl:
        auto_email_on = st.toggle(
            "Enable Automated Month-End Email",
            value=bool(email_cfg.get("enabled", False)),
            key="toggle_auto_email",
        )
        recipient_in = st.text_input(
            "Recipient Email",
            value=email_cfg.get("recipient_email", ""),
            placeholder="Recipient Email (e.g., raymond@gmail.com)",
            key="email_recipient_in",
            label_visibility="collapsed",
        )
        sender_in = st.text_input(
            "Sender Gmail",
            value=email_cfg.get("sender_email", ""),
            placeholder="Sender Gmail Address (SMTP)",
            key="email_sender_in",
            label_visibility="collapsed",
        )
        app_pass_in = st.text_input(
            "Gmail App Password",
            value=email_cfg.get("app_password", ""),
            type="password",
            placeholder="16-Character Gmail App Password",
            key="email_app_pass_in",
            label_visibility="collapsed",
        )

        b_save_em, b_send_now = st.columns(2)
        with b_save_em:
          if st.button("💾 Save Email Settings", key="btn_save_email", use_container_width=True):
            email_cfg["enabled"] = auto_email_on
            email_cfg["recipient_email"] = recipient_in.strip()
            email_cfg["sender_email"] = sender_in.strip()
            email_cfg["app_password"] = app_pass_in.strip()
            st.success("✅ Email notification settings saved!")
        with b_send_now:
          if st.button("📤 Send Report Now", key="btn_send_email_now", use_container_width=True):
            email_cfg["enabled"] = auto_email_on
            email_cfg["recipient_email"] = recipient_in.strip()
            email_cfg["sender_email"] = sender_in.strip()
            email_cfg["app_password"] = app_pass_in.strip()
            ok, feedback = send_monthly_statement_email(
                reason="Manual On-Demand Statement Request"
            )
            if ok:
              st.success(f"✅ {feedback}")
            else:
              st.error(f"❌ {feedback}")

      st.markdown(
          "<hr style='border-color: rgba(255,255,255,0.35);'>",
          unsafe_allow_html=True,
      )

      s2b_lbl, s2b_ctrl = st.columns([2, 1])
      with s2b_lbl:
        st.markdown("### 📅 Monthly Billing Cycle Reset")
        st.caption(
            "Auto-resets on the 1st of every month (CAT UTC+2). Clicking Reset"
            " emails your final monthly statement first (if enabled), then resets"
            " back to Band 1 ($0.0848/kWh incl. 6% REA) while preserving remaining kWh units."
        )
      with s2b_ctrl:
        if st.button(
            "🔄 Reset Billing Month", key="btn_reset_month", use_container_width=True
        ):
          if email_cfg.get("enabled"):
            send_monthly_statement_email(
                reason="Pre-Reset Statement (Manual Billing Cycle Reset)"
            )
          mqtt_client.publish(TOPIC_SETTINGS, "reset_month")
          shared_state["daily_kwh"] = {}
          shared_state["last_kwh"] = 0.0
          st.success("Billing cycle reset to Band 1 ($0.0848/kWh)!")

      st.markdown(
          "<hr style='border-color: rgba(255,255,255,0.35);'>",
          unsafe_allow_html=True,
      )

      s3_lbl, s3_ctrl = st.columns([2, 1])
      with s3_lbl:
        st.markdown("### 🔑 Change Admin PIN")
        st.caption("Update the 4–8 digit security PIN required to unlock Settings")
      with s3_ctrl:
        curr_pin_in = st.text_input(
            "Current PIN",
            type="password",
            max_chars=8,
            placeholder="Current PIN",
            key="curr_pin_input",
            label_visibility="collapsed",
        )
        new_pin_in = st.text_input(
            "New PIN",
            type="password",
            max_chars=8,
            placeholder="New PIN (4–8 digits)",
            key="new_pin_input",
            label_visibility="collapsed",
        )
        confirm_pin_in = st.text_input(
            "Confirm New PIN",
            type="password",
            max_chars=8,
            placeholder="Confirm New PIN",
            key="confirm_pin_input",
            label_visibility="collapsed",
        )
        if st.button("💾 Update PIN", key="btn_update_pin", use_container_width=True):
          if curr_pin_in != shared_state["admin_pin"]:
            st.error("❌ Current PIN is incorrect.")
          elif len(new_pin_in) < 4 or not new_pin_in.isdigit():
            st.error("❌ New PIN must be 4 to 8 digits.")
          elif new_pin_in != confirm_pin_in:
            st.error("❌ New PIN and confirmation do not match.")
          else:
            shared_state["admin_pin"] = new_pin_in
            st.success("✅ Admin PIN updated successfully!")

    st.markdown("</div>", unsafe_allow_html=True)

  # ----------------------------------------------------------
  # PAGE 6: ABOUT (WITH MOBILE ACCESS QR CODE)
  # ----------------------------------------------------------
  elif active_page == "ℹ️ About":
    st.markdown('<div class="dwin-panel">', unsafe_allow_html=True)
    st.markdown(
        "<h3 style='text-align: center;'>Version 1.0.0</h3>",
        unsafe_allow_html=True,
    )
    st.write("")

    about_col, qr_col = st.columns([2.2, 1])
    with about_col:
      st.markdown(
          """
        <p style='font-size: 18px; line-height: 1.6;'>
        The IoT Smart Energy Management System has been designed by <b>Raymond Midzi</b> as a final-year research project in partial fulfilment of the requirements for the Bachelor of Engineering (Hons) Degree in Mechatronics with Chinhoyi University of Technology, Zimbabwe.
        </p>
        <br>
        <p style='font-size: 18px; line-height: 1.6;'>
        <b>PROJECT FOCUS:</b> Real-Time Monitoring | Energy Analytics | Predictive Management | Intelligent Load Control
        </p>
        """,
          unsafe_allow_html=True,
      )
    with qr_col:
      qr_api = f"https://api.qrserver.com/v1/create-qr-code/?size=180x180&data={LIVE_APP_URL}"
      st.markdown(
          f"""
          <div class="dwin-subcard" style="text-align: center;">
              <div class="card-label">📱 Mobile Cloud Access</div>
              <img src="{qr_api}" alt="Dashboard QR Code" style="border-radius: 10px; border: 4px solid #ffffff; margin: 8px 0;" />
              <div class="card-note">Scan to open live dashboard on mobile</div>
          </div>
          """,
          unsafe_allow_html=True,
      )

    st.markdown("</div>", unsafe_allow_html=True)


render_active_page(page)