//! Zero-dependency built-in HTTP telemetry & live dashboard server on 127.0.0.1:20778.
//! Enforces a 16-connection concurrency cap, 1.5s socket deadlines, and zero production `.unwrap()`.

use crate::packet::TelemetryPacketV1;
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::sync::atomic::{AtomicUsize, Ordering};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::Duration;

pub const MAX_CONCURRENT_HTTP_CLIENTS: usize = 16;
pub const HTTP_IO_TIMEOUT: Duration = Duration::from_millis(1500);

#[derive(Default)]
pub struct SharedTelemetryState {
    pub latest: Option<TelemetryPacketV1>,
    pub packets_received: u64,
    pub dropped_packets: u64,
    pub laps_logged: u64,
    pub measured_hz: f32,
    pub coach_json: String,
}

struct ActiveClientGuard {
    counter: Arc<AtomicUsize>,
}

impl Drop for ActiveClientGuard {
    fn drop(&mut self) {
        self.counter.fetch_sub(1, Ordering::AcqRel);
    }
}

const DASHBOARD_HTML: &str = r#"<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<title>Project Vespera — Live UDP Telemetry</title>
<style>
  body { background:#0b0e14; color:#e6edf3; font-family:Consolas,monospace; margin:24px; }
  h1 { color:#e0282c; letter-spacing:1.5px; font-size:20px; margin-bottom:6px; }
  .sub { color:#8b949e; margin-bottom:18px; font-size:13px; }
  .grid { display:grid; grid-template-columns:repeat(4, minmax(180px,1fr)); gap:12px; max-width:960px; }
  .card { background:#131823; border:1px solid #252e40; border-radius:4px; padding:12px; }
  .lbl { color:#8b949e; font-size:11px; text-transform:uppercase; }
  .val { font-size:24px; font-weight:bold; margin-top:4px; color:#58a6ff; }
  .ok { color:#3fb950; }
</style>
</head>
<body>
  <h1>PROJECT VESPERA // RUST UDP TELEMETRY</h1>
  <div class="sub" id="status">Listening on UDP 127.0.0.1:20777 ...</div>
  <div class="grid">
    <div class="card"><div class="lbl">Vehicle</div><div class="val" id="car" style="font-size:15px">--</div></div>
    <div class="card"><div class="lbl">Speed (km/h)</div><div class="val" id="spd">0</div></div>
    <div class="card"><div class="lbl">RPM / Gear</div><div class="val" id="rpm">0 | N</div></div>
    <div class="card"><div class="lbl">Position / Lap</div><div class="val" id="pos">P- / L-</div></div>
    <div class="card"><div class="lbl">Lon / Lat G</div><div class="val" id="gf">0.0 / 0.0</div></div>
    <div class="card"><div class="lbl">Lap / Best</div><div class="val" id="lap" style="font-size:17px">--</div></div>
    <div class="card"><div class="lbl">Wear / Fuel</div><div class="val" id="sim" style="font-size:16px">--</div></div>
    <div class="card"><div class="lbl">Stream Hz / Drops</div><div class="val ok" id="pkts">0 Hz | 0</div></div>
  </div>
<script>
async function poll() {
  try {
    const r = await fetch('/api/telemetry');
    const d = await r.json();
    if (d.waiting) {
      document.getElementById('status').textContent = 'ONLINE — Waiting for VesperaUE5 UDP stream on 127.0.0.1:20777';
    } else {
      document.getElementById('status').textContent = 'LIVE ' + d.protocol + ' (' + d.measured_hz.toFixed(1) + ' Hz) — Seq #' + d.sequence + ' | DRS:' + (d.drs_active?'OPEN':'OFF') + ' | ' + (d.wet_weather?'WET':'DRY');
      document.getElementById('car').textContent = d.car_name;
      document.getElementById('spd').textContent = d.speed_kmh.toFixed(1);
      document.getElementById('rpm').textContent = Math.round(d.engine_rpm) + ' | G' + d.gear;
      document.getElementById('pos').textContent = 'P' + d.race_position + ' / L' + d.current_lap;
      document.getElementById('gf').textContent = d.lon_g.toFixed(2) + ' / ' + d.lat_g.toFixed(2);
      document.getElementById('lap').textContent = d.current_lap_time_sec.toFixed(2) + 's / ' + d.best_lap_time_sec.toFixed(2) + 's';
      document.getElementById('sim').textContent = Math.round(d.tire_wear*100) + '% | ' + d.fuel_kg.toFixed(1) + ' kg';
      document.getElementById('pkts').textContent = d.measured_hz.toFixed(0) + ' Hz | ' + d.dropped_packets;
    }
  } catch (e) {}
}
setInterval(poll, 100);
poll();
</script>
</body>
</html>"#;

pub fn spawn_http_server(bind_addr: String, state: Arc<Mutex<SharedTelemetryState>>) -> std::io::Result<()> {
    let listener = TcpListener::bind(&bind_addr)?;
    let active_clients = Arc::new(AtomicUsize::new(0));
    thread::spawn(move || {
        for mut stream in listener.incoming().flatten() {
            let prev = active_clients.fetch_add(1, Ordering::AcqRel);
            if prev >= MAX_CONCURRENT_HTTP_CLIENTS {
                active_clients.fetch_sub(1, Ordering::AcqRel);
                let _ = stream.set_write_timeout(Some(Duration::from_millis(250)));
                let _ = stream.write_all(
                    b"HTTP/1.1 503 Service Unavailable\r\nContent-Length: 4\r\nConnection: close\r\n\r\nbusy",
                );
                continue;
            }
            let guard = ActiveClientGuard {
                counter: Arc::clone(&active_clients),
            };
            let st = Arc::clone(&state);
            thread::spawn(move || {
                let _slot = guard;
                handle_client(stream, st);
            });
        }
    });
    Ok(())
}

fn handle_client(mut stream: TcpStream, state: Arc<Mutex<SharedTelemetryState>>) {
    let _ = stream.set_read_timeout(Some(HTTP_IO_TIMEOUT));
    let _ = stream.set_write_timeout(Some(HTTP_IO_TIMEOUT));

    let mut req_buf = [0u8; 1024];
    let n = match stream.read(&mut req_buf) {
        Ok(n) if n > 0 => n,
        _ => return,
    };
    let req = String::from_utf8_lossy(&req_buf[..n]);
    let first_line = req.lines().next().unwrap_or("");
    let path = first_line.split_whitespace().nth(1).unwrap_or("/");

    let (content_type, body) = if path.starts_with("/api/telemetry") {
        let guard = state.lock().unwrap_or_else(|e| e.into_inner());
        let json = match guard.latest {
            Some(pkt) => pkt.to_json(guard.packets_received, guard.dropped_packets, guard.laps_logged, guard.measured_hz),
            None => format!(
                "{{\"waiting\":true,\"packets_received\":{},\"dropped_packets\":{},\"laps_logged\":{}}}",
                guard.packets_received, guard.dropped_packets, guard.laps_logged
            ),
        };
        ("application/json", json)
    } else if path.starts_with("/api/coach") || path.starts_with("/coach") {
        let guard = state.lock().unwrap_or_else(|e| e.into_inner());
        let cj = if guard.coach_json.is_empty() {
            "{\"lap_analyzed\":0,\"lap_time_sec\":0.0,\"callouts\":[]}".to_string()
        } else {
            guard.coach_json.clone()
        };
        ("application/json", cj)
    } else if path.starts_with("/health") {
        ("application/json", "{\"status\":\"ok\",\"service\":\"vespera-telemetry\",\"protocol\":\"VSP1/VSP2\"}".to_string())
    } else {
        ("text/html; charset=utf-8", DASHBOARD_HTML.to_string())
    };

    let response = format!(
        "HTTP/1.1 200 OK\r\nContent-Type: {}\r\nAccess-Control-Allow-Origin: *\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
        content_type,
        body.len(),
        body
    );
    let _ = stream.write_all(response.as_bytes());
    let _ = stream.flush();
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::time::Instant;

    #[test]
    fn idle_client_times_out_without_blocking_health_endpoint() {
        let state = Arc::new(Mutex::new(SharedTelemetryState::default()));
        let probe = TcpListener::bind("127.0.0.1:0").expect("ephemeral port");
        let addr = probe.local_addr().expect("addr").to_string();
        drop(probe);

        spawn_http_server(addr.clone(), state).expect("spawn server");
        let _idle = TcpStream::connect(&addr).expect("connect idle");

        let t0 = Instant::now();
        let mut client = TcpStream::connect(&addr).expect("connect health");
        client.write_all(b"GET /health HTTP/1.1\r\nHost: localhost\r\n\r\n").expect("write");
        let mut resp = String::new();
        client.read_to_string(&mut resp).expect("read");
        assert!(resp.contains("200 OK"));
        assert!(t0.elapsed() < Duration::from_secs(2));
    }
}
