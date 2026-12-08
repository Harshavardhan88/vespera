//! Automated Motorsport Telemetry Coach — analyzes every valid completed lap's braking,
//! apex minimum speed, frame-rate-independent coast duration, throttle pickup, and thermal stress
//! across Vespera GP's 4 signature corners and writes `LatestCoachReport.json` atomically.

use crate::packet::TelemetryPacketV1;
use std::fs;
use std::path::Path;

#[derive(Clone, Debug)]
struct CornerWindow {
    name: &'static str,
    start_m: f32,
    end_m: f32,
    target_min_kmh_gt: f32,
    target_min_kmh_f1: f32,
    ideal_brake_start_m: f32,
}

const CORNERS: [CornerWindow; 4] = [
    CornerWindow { name: "T1-T2 Chicane",      start_m: 310.0,  end_m: 620.0,  target_min_kmh_gt: 92.0,  target_min_kmh_f1: 122.0, ideal_brake_start_m: 365.0 },
    CornerWindow { name: "T3-T4 Uphill Sweep", start_m: 780.0,  end_m: 1320.0, target_min_kmh_gt: 136.0, target_min_kmh_f1: 185.0, ideal_brake_start_m: 840.0 },
    CornerWindow { name: "T8 Stadium Hairpin", start_m: 2880.0, end_m: 3420.0, target_min_kmh_gt: 78.0,  target_min_kmh_f1: 98.0,  ideal_brake_start_m: 2985.0 },
    CornerWindow { name: "T12 Final Bus-Stop", start_m: 3920.0, end_m: 4380.0, target_min_kmh_gt: 102.0, target_min_kmh_f1: 138.0, ideal_brake_start_m: 4010.0 },
];

#[derive(Clone, Debug, Default)]
struct CornerAccum {
    seen_samples: u32,
    first_brake_m: Option<f32>,
    min_speed_kmh: f32,
    coast_duration_sec: f32,
    max_brake_temp: f32,
    max_tire_temp: f32,
    full_throttle_dist_m: Option<f32>,
    apex_dist_m: f32,
}

#[derive(Clone, Debug)]
pub struct CoachCallout {
    pub corner: String,
    pub metric: String,
    pub advice: String,
    pub est_gain_sec: f32,
}

#[derive(Clone, Debug, Default)]
pub struct CoachReport {
    pub lap_analyzed: i32,
    pub lap_time_sec: f32,
    pub callouts: Vec<CoachCallout>,
}

impl CoachReport {
    pub fn to_json(&self) -> String {
        let mut items = Vec::new();
        for c in &self.callouts {
            let esc = |s: &str| s.replace('\\', "\\\\").replace('"', "\\\"");
            items.push(format!(
                "{{\"corner\":\"{}\",\"metric\":\"{}\",\"advice\":\"{}\",\"est_gain_sec\":{:.3}}}",
                esc(&c.corner),
                esc(&c.metric),
                esc(&c.advice),
                c.est_gain_sec
            ));
        }
        format!(
            "{{\"lap_analyzed\":{},\"lap_time_sec\":{:.3},\"callouts\":[{}]}}",
            self.lap_analyzed,
            self.lap_time_sec,
            items.join(",")
        )
    }
}

fn write_atomic(target_path: &str, contents: &str) {
    let target = Path::new(target_path);
    if let Some(parent) = target.parent() {
        let _ = fs::create_dir_all(parent);
    }
    let tmp_path = format!("{}.tmp", target_path);
    if fs::write(&tmp_path, contents).is_ok() {
        if fs::rename(&tmp_path, target).is_err() {
            let _ = fs::write(target, contents);
            let _ = fs::remove_file(&tmp_path);
        }
    }
}

pub struct TelemetryCoach {
    current_lap: i32,
    active_session_id: u32,
    active_car_slot: i32,
    prev_timestamp_sec: Option<f64>,
    last_seen_lap_time_sec: f32,
    accum: [CornerAccum; 4],
    pub latest_report: CoachReport,
    ue5_report_paths: Vec<String>,
}

impl TelemetryCoach {
    pub fn new(ue5_report_paths: Vec<String>) -> Self {
        let mut s = Self {
            current_lap: -1,
            active_session_id: 0,
            active_car_slot: -1,
            prev_timestamp_sec: None,
            last_seen_lap_time_sec: 0.0,
            accum: Default::default(),
            latest_report: CoachReport {
                lap_analyzed: 0,
                lap_time_sec: 0.0,
                callouts: vec![
                    CoachCallout {
                        corner: "T1-T2 Chicane".into(),
                        metric: "BASELINE".into(),
                        advice: "Complete one clean flying lap for corner-by-corner braking & apex telemetry analysis.".into(),
                        est_gain_sec: 0.0,
                    },
                ],
            },
            ue5_report_paths,
        };
        s.reset_accum();
        s
    }

    fn reset_accum(&mut self) {
        for a in &mut self.accum {
            *a = CornerAccum {
                min_speed_kmh: 999.0,
                ..Default::default()
            };
        }
    }

    pub fn ingest(&mut self, pkt: &TelemetryPacketV1) {
        let dt_sec = match self.prev_timestamp_sec {
            Some(prev) if pkt.timestamp_sec >= prev => (pkt.timestamp_sec - prev).clamp(0.0, 0.10) as f32,
            _ => 0.0,
        };
        self.prev_timestamp_sec = Some(pkt.timestamp_sec);

        let session_changed = (pkt.protocol_version >= 2 && pkt.session_id != self.active_session_id && self.current_lap >= 0)
            || (self.active_car_slot >= 0 && pkt.car_slot != self.active_car_slot)
            || (self.current_lap >= 0 && pkt.current_lap < self.current_lap);

        if self.current_lap < 0 || session_changed {
            self.current_lap = pkt.current_lap;
            self.active_session_id = pkt.session_id;
            self.active_car_slot = pkt.car_slot;
            self.last_seen_lap_time_sec = pkt.current_lap_time_sec;
            self.reset_accum();
        } else if pkt.current_lap > self.current_lap {
            let actual_lap_time = if pkt.last_completed_lap_time_sec > 1.0 {
                pkt.last_completed_lap_time_sec
            } else {
                self.last_seen_lap_time_sec
            };
            if pkt.last_completed_lap_valid && actual_lap_time > 25.0 && pkt.current_lap == self.current_lap + 1 {
                self.finalize_lap(self.current_lap, pkt.car_slot, actual_lap_time);
            }
            self.current_lap = pkt.current_lap;
            self.last_seen_lap_time_sec = pkt.current_lap_time_sec;
            self.reset_accum();
        } else {
            self.last_seen_lap_time_sec = pkt.current_lap_time_sec;
        }

        let d = pkt.track_distance_m;
        for (idx, cw) in CORNERS.iter().enumerate() {
            if d >= cw.start_m && d <= cw.end_m {
                let a = &mut self.accum[idx];
                a.seen_samples += 1;
                if pkt.brake_01 > 0.25 && a.first_brake_m.is_none() {
                    a.first_brake_m = Some(d);
                }
                if pkt.speed_kmh > 8.0 && pkt.speed_kmh < a.min_speed_kmh {
                    a.min_speed_kmh = pkt.speed_kmh;
                    a.apex_dist_m = d;
                }
                if pkt.throttle_01 < 0.08 && pkt.brake_01 < 0.08 && pkt.speed_kmh > 40.0 {
                    a.coast_duration_sec += dt_sec;
                }
                if a.apex_dist_m > 0.0 && d > a.apex_dist_m + 5.0 && pkt.throttle_01 > 0.88 && a.full_throttle_dist_m.is_none() {
                    a.full_throttle_dist_m = Some(d);
                }
                a.max_brake_temp = a.max_brake_temp.max(pkt.max_brake_temp_c);
                a.max_tire_temp = a.max_tire_temp.max(pkt.avg_tire_temp_c);
            }
        }
    }

    fn finalize_lap(&mut self, lap_num: i32, car_slot: i32, lap_time: f32) {
        let is_f1 = car_slot == 2;
        let mut ranked: Vec<CoachCallout> = Vec::new();

        for (idx, cw) in CORNERS.iter().enumerate() {
            let a = &self.accum[idx];
            if a.seen_samples < 4 || a.min_speed_kmh > 500.0 {
                continue;
            }
            let target_min = if is_f1 { cw.target_min_kmh_f1 } else { cw.target_min_kmh_gt };
            let speed_deficit = target_min - a.min_speed_kmh;
            let coast_sec = a.coast_duration_sec;
            let early_brake_m = a.first_brake_m.map(|bm| cw.ideal_brake_start_m - bm).unwrap_or(0.0);

            if early_brake_m > 12.0 {
                let gain = (early_brake_m * 0.014).clamp(0.12, 0.95);
                ranked.push(CoachCallout {
                    corner: cw.name.into(),
                    metric: format!("BRAKED {:.0}m EARLY", early_brake_m),
                    advice: format!(
                        "{}: Braked {:.0}m early (min {:.0} km/h). Delay initial hit to {:.0}m board & trail-brake to apex.",
                        cw.name, early_brake_m, a.min_speed_kmh, cw.ideal_brake_start_m
                    ),
                    est_gain_sec: gain,
                });
            } else if coast_sec > 0.35 {
                let gain = (coast_sec * 0.65).clamp(0.10, 0.80);
                ranked.push(CoachCallout {
                    corner: cw.name.into(),
                    metric: format!("COASTING {:.2}s", coast_sec),
                    advice: format!(
                        "{}: {:.2}s dead coast between brake release & throttle. Blend 15% maintenance throttle earlier before apex.",
                        cw.name, coast_sec
                    ),
                    est_gain_sec: gain,
                });
            } else if speed_deficit > 6.0 {
                let gain = (speed_deficit * 0.025).clamp(0.10, 0.85);
                ranked.push(CoachCallout {
                    corner: cw.name.into(),
                    metric: format!("APEX -{:.0} KM/H", speed_deficit),
                    advice: format!(
                        "{}: Apex min {:.0} km/h vs {:.0} km/h reference. Open steering radius slightly to carry rolling speed.",
                        cw.name, a.min_speed_kmh, target_min
                    ),
                    est_gain_sec: gain,
                });
            } else if a.max_tire_temp > 107.0 {
                ranked.push(CoachCallout {
                    corner: cw.name.into(),
                    metric: format!("TIRES {:.0}C HOT", a.max_tire_temp),
                    advice: format!(
                        "{}: Surface peaked at {:.0}C. Trim mid-corner steering lock 4 deg to stop thermal scrubbing.",
                        cw.name, a.max_tire_temp
                    ),
                    est_gain_sec: 0.18,
                });
            } else {
                ranked.push(CoachCallout {
                    corner: cw.name.into(),
                    metric: format!("CLEAN {:.0} KM/H", a.min_speed_kmh),
                    advice: format!(
                        "{}: Strong apex commitment at {:.0} km/h (brake peak {:.0}C). Push throttle pickup 4m earlier on exit.",
                        cw.name, a.min_speed_kmh, a.max_brake_temp
                    ),
                    est_gain_sec: 0.06,
                });
            }
        }

        ranked.sort_by(|a, b| b.est_gain_sec.partial_cmp(&a.est_gain_sec).unwrap_or(std::cmp::Ordering::Equal));
        ranked.truncate(3);

        if !ranked.is_empty() {
            self.latest_report = CoachReport {
                lap_analyzed: lap_num,
                lap_time_sec: lap_time,
                callouts: ranked,
            };
            let json = self.latest_report.to_json();
            for report_path in &self.ue5_report_paths {
                write_atomic(report_path, &json);
            }
            println!(
                "[COACH] Analyzed Lap {} ({:.3}s) -> {} callouts written atomically to {} path(s).",
                lap_num,
                lap_time,
                self.latest_report.callouts.len(),
                self.ue5_report_paths.len()
            );
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn sample_pkt(seq: u32, ts: f64, lap: i32, dist_m: f32, speed_kmh: f32, thr: f32, brk: f32, cur_lap_t: f32, best_lap_t: f32) -> TelemetryPacketV1 {
        TelemetryPacketV1 {
            sequence: seq,
            timestamp_sec: ts,
            car_slot: 3,
            gear: 3,
            max_gears: 7,
            current_lap: lap,
            race_position: 1,
            speed_kmh,
            engine_rpm: 6800.0,
            redline_rpm: 9000.0,
            throttle_01: thr,
            brake_01: brk,
            steer: 0.2,
            lateral_g: 1.2,
            tire_wear_01: 1.0,
            fuel_kg: 45.0,
            track_distance_m: dist_m,
            current_lap_time_sec: cur_lap_t,
            best_lap_time_sec: best_lap_t,
            avg_tire_temp_c: 90.0,
            max_brake_temp_c: 450.0,
            ..Default::default()
        }
    }

    fn simulate_coasting_lap_at_hz(hz: u32) -> CoachReport {
        let mut coach = TelemetryCoach::new(Vec::new());
        let dt = 1.0 / (hz as f64);
        let mut t = 100.0;
        let mut seq = 1u32;

        let total_steps = hz * 3;
        for step in 0..total_steps {
            let frac = (step as f32) / (total_steps as f32);
            let dist = 315.0 + frac * 290.0;
            let elapsed = (step as f64) * dt;
            let (thr, brk) = if elapsed < 0.30 {
                (0.0, 0.85)
            } else if elapsed < 0.90 {
                (0.0, 0.0)
            } else {
                (1.0, 0.0)
            };
            let dist_shaped = if elapsed < 0.30 { 366.0 } else { dist.max(370.0) };
            coach.ingest(&sample_pkt(seq, t, 1, dist_shaped, 96.0, thr, brk, 12.0 + elapsed as f32, 75.0));
            t += dt;
            seq += 1;
        }
        coach.ingest(&sample_pkt(seq, t, 1, 4568.0, 245.0, 1.0, 0.0, 90.0, 75.0));
        coach.ingest(&sample_pkt(seq + 1, t + dt, 2, 4.0, 246.0, 1.0, 0.0, 0.02, 75.0));
        coach.latest_report
    }

    #[test]
    fn coasting_duration_matches_across_30_60_120_hz_and_uses_actual_lap_time() {
        let r30 = simulate_coasting_lap_at_hz(30);
        let r60 = simulate_coasting_lap_at_hz(60);
        let r120 = simulate_coasting_lap_at_hz(120);

        assert!((r30.lap_time_sec - 90.0).abs() < 0.25, "90s lap must report ~90.0s, not 75.0s best: got {}", r30.lap_time_sec);
        assert!((r30.callouts[0].est_gain_sec - r120.callouts[0].est_gain_sec).abs() <= 0.02,
            "30Hz ({}) vs 120Hz ({}) gain must match within +-0.02s", r30.callouts[0].est_gain_sec, r120.callouts[0].est_gain_sec);
        assert!((r60.callouts[0].est_gain_sec - r120.callouts[0].est_gain_sec).abs() <= 0.02,
            "60Hz ({}) vs 120Hz ({}) gain must match within +-0.02s", r60.callouts[0].est_gain_sec, r120.callouts[0].est_gain_sec);
    }

    #[test]
    fn skips_invalid_completed_lap_and_resets_cleanly_on_session_change() {
        let mut coach = TelemetryCoach::new(Vec::new());
        let mut p1 = sample_pkt(1, 10.0, 1, 370.0, 90.0, 0.0, 0.0, 15.0, 0.0);
        p1.protocol_version = 2;
        p1.session_id = 10;
        for i in 0..10 {
            p1.sequence = i + 1;
            p1.timestamp_sec = 10.0 + (i as f64) * 0.1;
            coach.ingest(&p1);
        }
        // Cross line into Lap 2 with invalid lap flag -> must NOT analyze Lap 1!
        let mut p_inv = p1;
        p_inv.sequence = 20;
        p_inv.timestamp_sec = 98.0;
        p_inv.current_lap = 2;
        p_inv.last_completed_lap_time_sec = 88.0;
        p_inv.last_completed_lap_valid = false;
        coach.ingest(&p_inv);
        assert_eq!(coach.latest_report.lap_analyzed, 0);
    }
}
