//! Exact 108-byte (`VSP1`) and 124-byte (`VSP2`) binary telemetry parser.
//! Enforces strict finite-float boundary parsing with zero production `.unwrap()` calls.

pub const PACKET_SIZE_V1: usize = 108;
pub const PACKET_SIZE_V2: usize = 124;
#[allow(dead_code)]
pub const PACKET_SIZE: usize = PACKET_SIZE_V1;
pub const MAGIC_VSP1: [u8; 4] = *b"VSP1";
pub const MAGIC_VSP2: [u8; 4] = *b"VSP2";

#[derive(Debug, Clone, Copy, PartialEq)]
pub struct TelemetryPacketV1 {
    pub protocol_version: u8,
    pub sequence: u32,
    pub timestamp_sec: f64,
    pub car_slot: i32,
    pub gear: i32,
    pub max_gears: i32,
    pub current_lap: i32,
    pub race_position: i32,
    pub flags: u32,
    pub speed_kmh: f32,
    pub engine_rpm: f32,
    pub redline_rpm: f32,
    pub throttle_01: f32,
    pub brake_01: f32,
    pub steer: f32,
    pub longitudinal_g: f32,
    pub lateral_g: f32,
    pub ers_battery_01: f32,
    pub tire_wear_01: f32,
    pub fuel_kg: f32,
    pub track_distance_m: f32,
    pub current_lap_time_sec: f32,
    pub best_lap_time_sec: f32,
    pub live_delta_sec: f32,
    pub avg_tire_temp_c: f32,
    pub max_brake_temp_c: f32,
    // VSP2 extensions (gracefully defaulted when decoding VSP1)
    pub session_id: u32,
    pub last_completed_lap_time_sec: f32,
    pub last_completed_lap_valid: bool,
    pub completed_laps: i32,
}

impl Default for TelemetryPacketV1 {
    fn default() -> Self {
        Self {
            protocol_version: 1,
            sequence: 0,
            timestamp_sec: 0.0,
            car_slot: 3,
            gear: 1,
            max_gears: 7,
            current_lap: 1,
            race_position: 1,
            flags: 0,
            speed_kmh: 0.0,
            engine_rpm: 1050.0,
            redline_rpm: 9000.0,
            throttle_01: 0.0,
            brake_01: 0.0,
            steer: 0.0,
            longitudinal_g: 0.0,
            lateral_g: 0.0,
            ers_battery_01: 0.0,
            tire_wear_01: 1.0,
            fuel_kg: 45.0,
            track_distance_m: 0.0,
            current_lap_time_sec: 0.0,
            best_lap_time_sec: 0.0,
            live_delta_sec: 0.0,
            avg_tire_temp_c: 80.0,
            max_brake_temp_c: 120.0,
            session_id: 0,
            last_completed_lap_time_sec: 0.0,
            last_completed_lap_valid: true,
            completed_laps: 0,
        }
    }
}

#[derive(Debug, PartialEq, Eq)]
pub enum ParseError {
    InvalidLength(usize),
    InvalidMagic([u8; 4]),
    NonFiniteFloat(&'static str),
}

impl TelemetryPacketV1 {
    pub fn parse(buf: &[u8]) -> Result<Self, ParseError> {
        if buf.len() != PACKET_SIZE_V1 && buf.len() != PACKET_SIZE_V2 {
            return Err(ParseError::InvalidLength(buf.len()));
        }
        let magic = [buf[0], buf[1], buf[2], buf[3]];
        let version = if magic == MAGIC_VSP1 && buf.len() == PACKET_SIZE_V1 {
            1u8
        } else if magic == MAGIC_VSP2 && buf.len() == PACKET_SIZE_V2 {
            2u8
        } else {
            return Err(ParseError::InvalidMagic(magic));
        };

        let r_u32 = |o: usize| u32::from_le_bytes([buf[o], buf[o + 1], buf[o + 2], buf[o + 3]]);
        let r_i32 = |o: usize| i32::from_le_bytes([buf[o], buf[o + 1], buf[o + 2], buf[o + 3]]);
        let r_f32 = |o: usize, name: &'static str| -> Result<f32, ParseError> {
            let v = f32::from_le_bytes([buf[o], buf[o + 1], buf[o + 2], buf[o + 3]]);
            if v.is_finite() {
                Ok(v)
            } else {
                Err(ParseError::NonFiniteFloat(name))
            }
        };
        let r_f64 = |o: usize, name: &'static str| -> Result<f64, ParseError> {
            let v = f64::from_le_bytes([
                buf[o], buf[o + 1], buf[o + 2], buf[o + 3],
                buf[o + 4], buf[o + 5], buf[o + 6], buf[o + 7],
            ]);
            if v.is_finite() {
                Ok(v)
            } else {
                Err(ParseError::NonFiniteFloat(name))
            }
        };

        let current_lap = r_i32(28);
        let (session_id, last_completed_lap_time_sec, last_completed_lap_valid, completed_laps) =
            if version == 2 {
                (
                    r_u32(108),
                    r_f32(112, "last_completed_lap_time_sec")?,
                    r_u32(116) != 0,
                    r_i32(120),
                )
            } else {
                (0u32, 0.0f32, true, (current_lap - 1).max(0))
            };

        Ok(Self {
            protocol_version: version,
            sequence: r_u32(4),
            timestamp_sec: r_f64(8, "timestamp_sec")?,
            car_slot: r_i32(16),
            gear: r_i32(20),
            max_gears: r_i32(24),
            current_lap,
            race_position: r_i32(32),
            flags: r_u32(36),
            speed_kmh: r_f32(40, "speed_kmh")?,
            engine_rpm: r_f32(44, "engine_rpm")?,
            redline_rpm: r_f32(48, "redline_rpm")?,
            throttle_01: r_f32(52, "throttle_01")?,
            brake_01: r_f32(56, "brake_01")?,
            steer: r_f32(60, "steer")?,
            longitudinal_g: r_f32(64, "longitudinal_g")?,
            lateral_g: r_f32(68, "lateral_g")?,
            ers_battery_01: r_f32(72, "ers_battery_01")?,
            tire_wear_01: r_f32(76, "tire_wear_01")?,
            fuel_kg: r_f32(80, "fuel_kg")?,
            track_distance_m: r_f32(84, "track_distance_m")?,
            current_lap_time_sec: r_f32(88, "current_lap_time_sec")?,
            best_lap_time_sec: r_f32(92, "best_lap_time_sec")?,
            live_delta_sec: r_f32(96, "live_delta_sec")?,
            avg_tire_temp_c: r_f32(100, "avg_tire_temp_c")?,
            max_brake_temp_c: r_f32(104, "max_brake_temp_c")?,
            session_id,
            last_completed_lap_time_sec,
            last_completed_lap_valid,
            completed_laps,
        })
    }

    #[allow(dead_code)]
    pub fn to_bytes(&self) -> [u8; PACKET_SIZE_V1] {
        let mut out = [0u8; PACKET_SIZE_V1];
        out[0..4].copy_from_slice(&MAGIC_VSP1);
        out[4..8].copy_from_slice(&self.sequence.to_le_bytes());
        out[8..16].copy_from_slice(&self.timestamp_sec.to_le_bytes());
        out[16..20].copy_from_slice(&self.car_slot.to_le_bytes());
        out[20..24].copy_from_slice(&self.gear.to_le_bytes());
        out[24..28].copy_from_slice(&self.max_gears.to_le_bytes());
        out[28..32].copy_from_slice(&self.current_lap.to_le_bytes());
        out[32..36].copy_from_slice(&self.race_position.to_le_bytes());
        out[36..40].copy_from_slice(&self.flags.to_le_bytes());
        out[40..44].copy_from_slice(&self.speed_kmh.to_le_bytes());
        out[44..48].copy_from_slice(&self.engine_rpm.to_le_bytes());
        out[48..52].copy_from_slice(&self.redline_rpm.to_le_bytes());
        out[52..56].copy_from_slice(&self.throttle_01.to_le_bytes());
        out[56..60].copy_from_slice(&self.brake_01.to_le_bytes());
        out[60..64].copy_from_slice(&self.steer.to_le_bytes());
        out[64..68].copy_from_slice(&self.longitudinal_g.to_le_bytes());
        out[68..72].copy_from_slice(&self.lateral_g.to_le_bytes());
        out[72..76].copy_from_slice(&self.ers_battery_01.to_le_bytes());
        out[76..80].copy_from_slice(&self.tire_wear_01.to_le_bytes());
        out[80..84].copy_from_slice(&self.fuel_kg.to_le_bytes());
        out[84..88].copy_from_slice(&self.track_distance_m.to_le_bytes());
        out[88..92].copy_from_slice(&self.current_lap_time_sec.to_le_bytes());
        out[92..96].copy_from_slice(&self.best_lap_time_sec.to_le_bytes());
        out[96..100].copy_from_slice(&self.live_delta_sec.to_le_bytes());
        out[100..104].copy_from_slice(&self.avg_tire_temp_c.to_le_bytes());
        out[104..108].copy_from_slice(&self.max_brake_temp_c.to_le_bytes());
        out
    }

    #[allow(dead_code)]
    pub fn to_bytes_v2(&self) -> [u8; PACKET_SIZE_V2] {
        let mut out = [0u8; PACKET_SIZE_V2];
        out[0..108].copy_from_slice(&self.to_bytes());
        out[0..4].copy_from_slice(&MAGIC_VSP2);
        out[108..112].copy_from_slice(&self.session_id.to_le_bytes());
        out[112..116].copy_from_slice(&self.last_completed_lap_time_sec.to_le_bytes());
        out[116..120].copy_from_slice(&(if self.last_completed_lap_valid { 1u32 } else { 0u32 }).to_le_bytes());
        out[120..124].copy_from_slice(&self.completed_laps.to_le_bytes());
        out
    }

    pub fn drs_active(&self) -> bool { (self.flags & 1) != 0 }
    pub fn ers_deploying(&self) -> bool { (self.flags & 2) != 0 }
    pub fn wet_weather(&self) -> bool { (self.flags & 4) != 0 }
    pub fn in_pit_service(&self) -> bool { (self.flags & 8) != 0 }

    pub fn car_name(&self) -> &'static str {
        match self.car_slot {
            1 => "BMW M4 (Dev Lab)",
            2 => "Apex F1-26 (Dev Lab)",
            3 => "Porsche 911 GT3 RS (992)",
            _ => "Vespera Prototype",
        }
    }

    pub fn to_json(&self, packets_received: u64, dropped_packets: u64, laps_logged: u64, measured_hz: f32) -> String {
        let proto = if self.protocol_version == 2 { "VSP2" } else { "VSP1" };
        let safe_hz = if measured_hz.is_finite() && measured_hz >= 0.0 { measured_hz } else { 0.0 };
        format!(
            "{{\"protocol\":\"{}\",\"measured_hz\":{:.1},\"packets_received\":{},\"dropped_packets\":{},\"laps_logged\":{},\"session_id\":{},\"sequence\":{},\"timestamp_sec\":{:.4},\"car_slot\":{},\"car_name\":\"{}\",\"gear\":{},\"max_gears\":{},\"current_lap\":{},\"completed_laps\":{},\"race_position\":{},\"drs_active\":{},\"ers_deploying\":{},\"wet_weather\":{},\"in_pit_service\":{},\"speed_kmh\":{:.2},\"engine_rpm\":{:.1},\"redline_rpm\":{:.1},\"throttle\":{:.3},\"brake\":{:.3},\"steer\":{:.3},\"lon_g\":{:.3},\"lat_g\":{:.3},\"ers_battery\":{:.3},\"tire_wear\":{:.3},\"fuel_kg\":{:.2},\"track_distance_m\":{:.2},\"current_lap_time_sec\":{:.3},\"last_lap_time_sec\":{:.3},\"best_lap_time_sec\":{:.3},\"live_delta_sec\":{:.3},\"avg_tire_temp_c\":{:.1},\"max_brake_temp_c\":{:.1}}}",
            proto,
            safe_hz,
            packets_received,
            dropped_packets,
            laps_logged,
            self.session_id,
            self.sequence,
            self.timestamp_sec,
            self.car_slot,
            self.car_name(),
            self.gear,
            self.max_gears,
            self.current_lap,
            self.completed_laps,
            self.race_position,
            self.drs_active(),
            self.ers_deploying(),
            self.wet_weather(),
            self.in_pit_service(),
            self.speed_kmh,
            self.engine_rpm,
            self.redline_rpm,
            self.throttle_01,
            self.brake_01,
            self.steer,
            self.longitudinal_g,
            self.lateral_g,
            self.ers_battery_01,
            self.tire_wear_01,
            self.fuel_kg,
            self.track_distance_m,
            self.current_lap_time_sec,
            self.last_completed_lap_time_sec,
            self.best_lap_time_sec,
            self.live_delta_sec,
            self.avg_tire_temp_c,
            self.max_brake_temp_c
        )
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn roundtrip_exact_108_and_124_bytes() {
        let pkt = TelemetryPacketV1 {
            protocol_version: 1,
            sequence: 4242,
            timestamp_sec: 1234.5678,
            car_slot: 3,
            gear: 6,
            max_gears: 7,
            current_lap: 3,
            race_position: 1,
            flags: 0b0011,
            speed_kmh: 282.75,
            engine_rpm: 8650.5,
            redline_rpm: 9000.0,
            throttle_01: 1.0,
            brake_01: 0.0,
            steer: -0.125,
            longitudinal_g: 0.82,
            lateral_g: 1.65,
            ers_battery_01: 0.0,
            tire_wear_01: 0.91,
            fuel_kg: 38.4,
            track_distance_m: 2812.4,
            current_lap_time_sec: 54.321,
            best_lap_time_sec: 95.412,
            live_delta_sec: -0.245,
            avg_tire_temp_c: 91.5,
            max_brake_temp_c: 640.0,
            session_id: 0,
            last_completed_lap_time_sec: 0.0,
            last_completed_lap_valid: true,
            completed_laps: 2,
        };
        let bytes = pkt.to_bytes();
        assert_eq!(bytes.len(), 108);
        let decoded = TelemetryPacketV1::parse(&bytes).expect("must decode valid 108B VSP1 packet");
        assert_eq!(decoded, pkt);
        assert!(decoded.drs_active());
        assert!(decoded.ers_deploying());

        let mut pkt2 = pkt;
        pkt2.protocol_version = 2;
        pkt2.session_id = 77;
        pkt2.last_completed_lap_time_sec = 96.125;
        pkt2.last_completed_lap_valid = false;
        pkt2.completed_laps = 2;
        let bytes2 = pkt2.to_bytes_v2();
        assert_eq!(bytes2.len(), 124);
        let decoded2 = TelemetryPacketV1::parse(&bytes2).expect("must decode valid 124B VSP2 packet");
        assert_eq!(decoded2, pkt2);
    }

    #[test]
    fn rejects_bad_magic_and_short_packet() {
        assert_eq!(TelemetryPacketV1::parse(&[0u8; 64]), Err(ParseError::InvalidLength(64)));
        let mut bad = [0u8; 108];
        bad[0..4].copy_from_slice(b"NOPE");
        assert_eq!(TelemetryPacketV1::parse(&bad), Err(ParseError::InvalidMagic(*b"NOPE")));
    }

    #[test]
    fn rejects_nan_or_infinite_floats() {
        let mut pkt = TelemetryPacketV1 {
            speed_kmh: f32::NAN,
            ..Default::default()
        };
        let nan_bytes = pkt.to_bytes();
        assert_eq!(
            TelemetryPacketV1::parse(&nan_bytes),
            Err(ParseError::NonFiniteFloat("speed_kmh"))
        );

        pkt.speed_kmh = 180.0;
        pkt.timestamp_sec = f64::INFINITY;
        let inf_bytes = pkt.to_bytes();
        assert_eq!(
            TelemetryPacketV1::parse(&inf_bytes),
            Err(ParseError::NonFiniteFloat("timestamp_sec"))
        );
    }
}
