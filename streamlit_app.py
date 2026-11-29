--- app.py
+++ app.py
@@ -438,24 +438,31 @@
     pass
 
 
-def _build_ws_mqtt_client():
-  unique_id = f"SEMS-WebWS-{uuid.uuid4().hex[:8]}"
-  if hasattr(mqtt, "CallbackAPIVersion"):
-    c = mqtt.Client(
-        callback_api_version=mqtt.CallbackAPIVersion.VERSION1,
-        client_id=unique_id,
-        transport="websockets",
-    )
-  else:
-    c = mqtt.Client(client_id=unique_id, transport="websockets")
-  c.ws_set_options(path="/mqtt")
+def _build_mqtt_client(use_websockets: bool = False):
+  unique_id = f"SEMS-Web-{uuid.uuid4().hex[:8]}"
+  transport_mode = "websockets" if use_websockets else "tcp"
+  port_num = MQTT_WS_PORT if use_websockets else MQTT_PORT
+  if hasattr(mqtt, "CallbackAPIVersion"):
+    c = mqtt.Client(
+        callback_api_version=mqtt.CallbackAPIVersion.VERSION1,
+        client_id=unique_id,
+        transport=transport_mode,
+    )
+  else:
+    c = mqtt.Client(client_id=unique_id, transport=transport_mode)
+  if use_websockets:
+    c.ws_set_options(path="/mqtt")
   c.on_connect = on_connect
   c.on_disconnect = on_disconnect
   c.on_message = on_message
   c.reconnect_delay_set(min_delay=1, max_delay=5)
-  c.connect_async(MQTT_BROKER, MQTT_WS_PORT, 60)
+  c.connect_async(MQTT_BROKER, port_num, 60)
   c.loop_start()
   return c
 
 
 @st.cache_resource
 def init_mqtt():
-  return _build_ws_mqtt_client()
+  # Try standard TCP port 1883 first (fastest & matches ESP32), fallback to WebSockets 8000
+  try:
+    return _build_mqtt_client(use_websockets=False)
+  except Exception:
+    return _build_mqtt_client(use_websockets=True)
 
 
 mqtt_client = init_mqtt()
@@ -495,10 +502,13 @@
 @st.fragment(run_every=2 if auto_refresh else None)
 def render_active_page(active_page):
   now_ts = time.time()
   if not shared_state.get("mqtt_connected", False):
-    if now_ts - shared_state.get("last_reconnect_attempt", 0.0) >= 8.0:
+    if now_ts - shared_state.get("last_reconnect_attempt", 0.0) >= 10.0:
       shared_state["last_reconnect_attempt"] = now_ts
+      use_ws = shared_state.get("toggle_ws", False)
+      shared_state["toggle_ws"] = not use_ws
       try:
-        mqtt_client.reconnect()
+        mqtt_client.loop_stop()
+        new_c = _build_mqtt_client(use_websockets=use_ws)
+        globals()["mqtt_client"] = new_c
       except Exception:
         pass
   else: