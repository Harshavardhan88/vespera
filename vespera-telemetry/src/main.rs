mod coach;
mod http_server;
mod logger;
mod packet;

use coach::TelemetryCoach;
use http_server::{spawn_http_server, SharedTelemetryState};
use logger::LapCsvLogger;
use packet::{TelemetryPacketV1, PACKET_SIZE_V1, PACKET_SIZE_V2};
use std::env;
use std::net::UdpSocket;
use std::sync::{Arc, Mutex};
use std::time::{Duration, Instant};

fn main() {
    let udp_bind = env::var("VESPERA_UDP_ADDR").unwrap_or_else(|_| "127.0.0.1:20777".to_string());
    let http_bind = env::var("VESPERA_HTTP_ADDR").unwrap_or_else(|_| "127.0.0.1:20778".to_string());
    let studio_root = env::var("VESPERA_ROOT").unwrap_or_else(|_| r"V:\VesperaStudio".to_string());
    let log_dir = env::var("VESPERA_LOG_DIR")
        .unwrap_or_else(|_| format!(r"{}\TelemetryLogs", studio_root));
    let coach_outs: Vec<String> = match env::var("VESPERA_COACH_FILE") {
        Ok(p) if !p.trim().is_empty() => vec![p],
        _ => {
            let mut paths = vec![format!(
                r"{}\Project\VesperaUE5\Saved\VesperaRecords\LatestCoachReport.json",
                studio_root
            )];
            if let Ok(local_app_data) = env::var("LOCALAPPDATA") {
                if !local_app_data.trim().is_empty() {
                    let pkg_path = std::path::PathBuf::from(local_app_data)
                        .join("VesperaUE5")
                        .join("Saved")
                        .join("VesperaRecords")
                        .join("LatestCoachReport.json");
                    paths.push(pkg_path.to_string_lossy().into_owned());
                }
            }
            paths
        }
    };

    println!("====================================================================");
    println!("  PROJECT VESPERA — Standalone Rust UDP Telemetry & Coach Service");
    println!("  UDP Receiver  : {} (Protocols VSP1 108B / VSP2 124B)", udp_bind);
    println!("  Live Dashboard: http://{}/", http_bind);
    println!("  JSON API      : http://{}/api/telemetry", http_bind);
    println!("  MoTeC CSV Dir : {}", log_dir);
    println!("  Coach Outputs : {}", coach_outs.join(" | "));
    println!("====================================================================");

    let state = Arc::new(Mutex::new(SharedTelemetryState::default()));
    if let Err(e) = spawn_http_server(http_bind.clone(), Arc::clone(&state)) {
        eprintln!("[ERROR] Failed to bind HTTP dashboard port {}: {}", http_bind, e);
        return;
    }

    let socket = match UdpSocket::bind(&udp_bind) {
        Ok(s) => s,
        Err(e) => {
            eprintln!("[ERROR] Failed to bind UDP telemetry port {}: {}", udp_bind, e);
            return;
        }
    };
    let _ = socket.set_read_timeout(Some(Duration::from_millis(500)));

    let mut csv_logger = match LapCsvLogger::new(&log_dir) {
        Ok(l) => l,
        Err(e) => {
            eprintln!("[ERROR] Failed to initialize CSV telemetry logger at {}: {}", log_dir, e);
            return;
        }
    };
    let mut coach = TelemetryCoach::new(coach_outs);
    let mut buf = [0u8; 512];
    let mut last_seq: Option<u32> = None;
    let mut last_print = Instant::now();
    let mut window_start = Instant::now();
    let mut window_pkts: u32 = 0;
    let mut measured_hz: f32 = 0.0;

    loop {
        match socket.recv_from(&mut buf) {
            Ok((len, _src)) => {
                if len != PACKET_SIZE_V1 && len != PACKET_SIZE_V2 {
                    continue;
                }
                if let Ok(pkt) = TelemetryPacketV1::parse(&buf[..len]) {
                    let mut dropped_now = 0u64;
                    if let Some(prev) = last_seq {
                        if pkt.sequence > prev + 1 {
                            dropped_now = (pkt.sequence - prev - 1) as u64;
                        }
                    }
                    last_seq = Some(pkt.sequence);
                    window_pkts += 1;
                    let win_sec = window_start.elapsed().as_secs_f32();
                    if win_sec >= 0.50 {
                        measured_hz = (window_pkts as f32) / win_sec;
                        window_pkts = 0;
                        window_start = Instant::now();
                    }

                    csv_logger.record(&pkt);
                    coach.ingest(&pkt);

                    {
                        let mut guard = state.lock().unwrap_or_else(|e| e.into_inner());
                        guard.latest = Some(pkt);
                        guard.packets_received += 1;
                        guard.dropped_packets += dropped_now;
                        guard.laps_logged = csv_logger.completed_laps_logged;
                        guard.measured_hz = measured_hz;
                        guard.coach_json = coach.latest_report.to_json();
                    }

                    if last_print.elapsed() >= Duration::from_secs(1) {
                        println!(
                            "[VSP{}] #{} ({:.0} Hz) | {} | {:.1} km/h | {:.0} RPM G{} | Lap {} P{} | Dist {:.0}m",
                            pkt.protocol_version,
                            pkt.sequence,
                            measured_hz,
                            pkt.car_name(),
                            pkt.speed_kmh,
                            pkt.engine_rpm,
                            pkt.gear,
                            pkt.current_lap,
                            pkt.race_position,
                            pkt.track_distance_m
                        );
                        last_print = Instant::now();
                    }
                }
            }
            Err(_) => {}
        }
    }
}
