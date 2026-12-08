//! MoTeC-compatible CSV lap telemetry logger & best-lap JSON summary writer.

use crate::packet::TelemetryPacketV1;
use std::fs::{self, File};
use std::io::{BufWriter, Write};
use std::path::{Path, PathBuf};
use std::time::{SystemTime, UNIX_EPOCH};

pub struct LapCsvLogger {
    out_dir: PathBuf,
    active_lap: i32,
    active_car_slot: i32,
    writer: Option<BufWriter<File>>,
    active_path: Option<PathBuf>,
    peak_speed_kmh: f32,
    peak_lat_g: f32,
    peak_brake_g: f32,
    samples_in_lap: u64,
    pub completed_laps_logged: u64,
}

impl LapCsvLogger {
    pub fn new(out_dir: impl AsRef<Path>) -> std::io::Result<Self> {
        let dir = out_dir.as_ref().to_path_buf();
        fs::create_dir_all(&dir)?;
        Ok(Self {
            out_dir: dir,
            active_lap: -1,
            active_car_slot: -1,
            writer: None,
            active_path: None,
            peak_speed_kmh: 0.0,
            peak_lat_g: 0.0,
            peak_brake_g: 0.0,
            samples_in_lap: 0,
            completed_laps_logged: 0,
        })
    }

    pub fn record(&mut self, pkt: &TelemetryPacketV1) {
        if pkt.current_lap != self.active_lap || pkt.car_slot != self.active_car_slot {
            self.finish_active_lap(pkt.best_lap_time_sec);
            self.start_new_lap(pkt);
        }

        self.peak_speed_kmh = self.peak_speed_kmh.max(pkt.speed_kmh);
        self.peak_lat_g = self.peak_lat_g.max(pkt.lateral_g.abs());
        if pkt.longitudinal_g < 0.0 {
            self.peak_brake_g = self.peak_brake_g.max(-pkt.longitudinal_g);
        }
        self.samples_in_lap += 1;

        if let Some(ref mut w) = self.writer {
            let _ = writeln!(
                w,
                "{},{:.4},{:.2},{:.2},{:.1},{},{:.3},{:.3},{:.3},{:.3},{:.3},{:.3},{:.3},{:.2},{:.3},{:.3},{:.1},{:.1},{},{},{},{}",
                pkt.sequence,
                pkt.timestamp_sec,
                pkt.track_distance_m,
                pkt.speed_kmh,
                pkt.engine_rpm,
                pkt.gear,
                pkt.throttle_01,
                pkt.brake_01,
                pkt.steer,
                pkt.longitudinal_g,
                pkt.lateral_g,
                pkt.ers_battery_01,
                pkt.tire_wear_01,
                pkt.fuel_kg,
                pkt.current_lap_time_sec,
                pkt.live_delta_sec,
                pkt.avg_tire_temp_c,
                pkt.max_brake_temp_c,
                pkt.drs_active() as u8,
                pkt.ers_deploying() as u8,
                pkt.wet_weather() as u8,
                pkt.in_pit_service() as u8
            );
            if self.samples_in_lap % 30 == 0 {
                let _ = w.flush();
            }
        }
    }

    fn start_new_lap(&mut self, pkt: &TelemetryPacketV1) {
        let ts = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .map(|d| d.as_secs())
            .unwrap_or(0);
        let fname = format!("vespera_car{}_lap{}_{}.csv", pkt.car_slot, pkt.current_lap, ts);
        let path = self.out_dir.join(fname);
        if let Ok(file) = File::create(&path) {
            let mut w = BufWriter::new(file);
            let _ = writeln!(
                w,
                "seq,timestamp_s,dist_m,speed_kmh,rpm,gear,throttle,brake,steer,lon_g,lat_g,ers_01,tire_wear_01,fuel_kg,lap_time_s,delta_s,tire_temp_c,brake_temp_c,drs,ers_deploy,wet,pit"
            );
            self.writer = Some(w);
            self.active_path = Some(path);
        }
        self.active_lap = pkt.current_lap;
        self.active_car_slot = pkt.car_slot;
        self.peak_speed_kmh = 0.0;
        self.peak_lat_g = 0.0;
        self.peak_brake_g = 0.0;
        self.samples_in_lap = 0;
    }

    pub fn finish_active_lap(&mut self, best_lap_sec: f32) {
        if let Some(mut w) = self.writer.take() {
            let _ = w.flush();
            if self.samples_in_lap > 0 {
                self.completed_laps_logged += 1;
                if let Some(ref csv_path) = self.active_path {
                    let json_path = csv_path.with_extension("summary.json");
                    let summary = format!(
                        "{{\"car_slot\":{},\"lap\":{},\"samples\":{},\"peak_speed_kmh\":{:.2},\"peak_lateral_g\":{:.3},\"peak_braking_g\":{:.3},\"session_best_lap_sec\":{:.3}}}\n",
                        self.active_car_slot,
                        self.active_lap,
                        self.samples_in_lap,
                        self.peak_speed_kmh,
                        self.peak_lat_g,
                        self.peak_brake_g,
                        best_lap_sec
                    );
                    let _ = fs::write(json_path, summary);
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::env;

    #[test]
    fn logs_csv_and_summary_cleanly() {
        let tmp = env::temp_dir().join("vespera_telemetry_unit_test");
        let _ = fs::remove_dir_all(&tmp);
        let mut logger = LapCsvLogger::new(&tmp).expect("create logger");

        let mut p1 = TelemetryPacketV1 {
            sequence: 1, timestamp_sec: 1.0, car_slot: 1, gear: 3, max_gears: 6,
            current_lap: 1, race_position: 1, flags: 1, speed_kmh: 210.5,
            engine_rpm: 6800.0, redline_rpm: 7800.0, throttle_01: 1.0, brake_01: 0.0,
            steer: 0.1, longitudinal_g: 0.8, lateral_g: 1.9, ers_battery_01: 1.0,
            tire_wear_01: 0.99, fuel_kg: 47.2, track_distance_m: 1200.0,
            current_lap_time_sec: 22.5, best_lap_time_sec: 95.1, live_delta_sec: -0.1,
            avg_tire_temp_c: 84.0, max_brake_temp_c: 420.0,
            ..Default::default()
        };
        logger.record(&p1);
        p1.sequence = 2;
        p1.current_lap = 2;
        logger.record(&p1);
        logger.finish_active_lap(95.1);

        assert_eq!(logger.completed_laps_logged, 2);
        let files: Vec<_> = fs::read_dir(&tmp).unwrap().collect();
        assert!(files.len() >= 4); // 2 csv + 2 summary.json
        let _ = fs::remove_dir_all(&tmp);
    }
}
