(() => {
  'use strict';

  const PACKET_MAGIC = 0x56;
  const PKT_STATE = 0x01;
  const PKT_PING  = 0x02;
  const PKT_PONG  = 0x03;

  const BLE_SERVICE_UUID = '76657370-6572-6170-6164-000000000001';
  const BLE_STATE_UUID   = '76657370-6572-6170-6164-000000000002';
  const BLE_PING_UUID    = '76657370-6572-6170-6164-000000000003';

  const BTN = {
    UP:    0x0001,
    DOWN:  0x0002,
    LEFT:  0x0004,
    RIGHT: 0x0008,
    START: 0x0010, // ESC / Pause
    BACK:  0x0020, // R / Reset
    LB:    0x0100, // Q / Shift Down
    RB:    0x0200, // E / Shift Up
    GUIDE: 0x0400, // ENTER / OK
    A:     0x1000, // SPACE / Handbrake
    B:     0x2000, // B / ERS
    X:     0x4000, // F / DRS
    Y:     0x8000, // C / Camera
  };

  // Selectable Gyro full-lock angles (deg): 16 deg default = effortless instant wrist turn!
  const GYRO_LOCK_PRESETS = [16, 12, 22];
  let gyroLockIdx = 0;

  const state = {
    seq: 0,
    buttons: 0,
    lx: 0,
    lt: 0,
    rt: 0,
    gyroEnabled: false,
    gyroRawDeg: 0,
    gyroZeroDeg: 0,
    gyroSteer: 0,
    gyroGotMotion: false,
    touchSteer: 0,
    touchSteerActive: false,
  };

  const frameBuf = new ArrayBuffer(16);
  const frameView = new DataView(frameBuf);
  const pingBuf = new ArrayBuffer(6);
  const pingView = new DataView(pingBuf);

  const connDot = document.getElementById('connDot');
  const connMode = document.getElementById('connMode');
  const pingReadout = document.getElementById('pingReadout');
  const hzReadout = document.getElementById('hzReadout');
  const steerTrack = document.getElementById('steerTrack');
  const steerFill = document.getElementById('steerFill');
  const steerKnob = document.getElementById('steerKnob');
  const steerDeg = document.getElementById('steerDeg');
  const thrPct = document.getElementById('thrPct');
  const brkPct = document.getElementById('brkPct');
  const btnBle = document.getElementById('btnBle');
  const btnGyro = document.getElementById('btnGyro');
  const btnSens = document.getElementById('btnSens');
  const btnZero = document.getElementById('btnZero');
  const btnFs = document.getElementById('btnFs');

  let ws = null;
  let bleDevice = null;
  let bleStateChar = null;
  let blePingChar = null;
  let bleBusy = false;
  let sentCount = 0;
  let lastPingSentAt = 0;
  let pingSeq = 1;

  function setStatus(mode, cls) {
    connMode.textContent = mode;
    connDot.className = 'led ' + cls;
  }

  function haptic(ms = 8) {
    if (navigator.vibrate) navigator.vibrate(ms);
  }

  // ---- 1. Low-Latency Binary WebSocket (120Hz WS / WSS) ----
  function connectWebSocket() {
    if (bleStateChar) return;
    const proto = location.protocol === 'https:' ? 'wss:' : 'ws:';
    ws = new WebSocket(`${proto}//${location.host}/ws`);
    ws.binaryType = 'arraybuffer';

    ws.onopen = () => {
      if (!bleStateChar) setStatus(location.protocol === 'https:' ? 'WSS 120HZ' : 'WI-FI 120HZ', 'online');
    };
    ws.onmessage = (ev) => {
      if (!(ev.data instanceof ArrayBuffer) || ev.data.byteLength < 6) return;
      const dv = new DataView(ev.data);
      if (dv.getUint8(0) === PACKET_MAGIC && dv.getUint8(1) === PKT_PONG) {
        const rtt = performance.now() - lastPingSentAt;
        pingReadout.textContent = `${rtt.toFixed(1)} ms`;
      }
    };
    ws.onclose = () => {
      if (!bleStateChar) {
        setStatus('RECONNECTING', 'offline');
        setTimeout(connectWebSocket, 1000);
      }
    };
    ws.onerror = () => { try { ws.close(); } catch (_) {} };
  }

  // ---- 2. Direct Bluetooth LE GATT ----
  btnBle.addEventListener('click', async () => {
    if (bleStateChar) {
      try { bleDevice.gatt.disconnect(); } catch (_) {}
      bleStateChar = null;
      blePingChar = null;
      btnBle.classList.remove('active');
      btnBle.textContent = 'BT';
      connectWebSocket();
      return;
    }
    if (!window.isSecureContext && location.hostname !== 'localhost' && location.hostname !== '127.0.0.1') {
      const httpsUrl = `https://${location.hostname}:4748/`;
      if (confirm(`Bluetooth & Gyro require HTTPS.\n\nSwitch to ${httpsUrl}?`)) location.href = httpsUrl;
      return;
    }
    if (!navigator.bluetooth) {
      alert('iOS Safari blocks WebBluetooth.\n\nUse Bluefy (free iOS WebBLE browser) for Bluetooth, or stay here on WSS for 1-3ms ping + instant Gyro!');
      return;
    }
    try {
      bleDevice = await navigator.bluetooth.requestDevice({
        filters: [{ services: [BLE_SERVICE_UUID] }],
        optionalServices: [BLE_SERVICE_UUID]
      });
      bleDevice.addEventListener('gattserverdisconnected', () => {
        bleStateChar = null;
        blePingChar = null;
        btnBle.classList.remove('active');
        btnBle.textContent = 'BT';
        setStatus('BLE LOST', 'offline');
        connectWebSocket();
      });
      const server = await bleDevice.gatt.connect();
      const service = await server.getPrimaryService(BLE_SERVICE_UUID);
      bleStateChar = await service.getCharacteristic(BLE_STATE_UUID);
      try {
        blePingChar = await service.getCharacteristic(BLE_PING_UUID);
        await blePingChar.startNotifications();
        blePingChar.addEventListener('characteristicvaluechanged', () => {
          const rtt = performance.now() - lastPingSentAt;
          pingReadout.textContent = `${rtt.toFixed(1)} ms`;
        });
      } catch (_) {}
      if (ws) { try { ws.close(); } catch (_) {} }
      btnBle.classList.add('active');
      btnBle.textContent = 'BT ON';
      setStatus('BLUETOOTH LE', 'ble');
      haptic(18);
    } catch (_) {}
  });

  // ---- 3. Instant, Zero-Lag Gyro Steering (+/- 16 deg full lock, 1.2 deg deadzone, 88% instant response!) ----
  function getLandscapeSign() {
    const angle = (screen.orientation && typeof screen.orientation.angle === 'number')
      ? screen.orientation.angle
      : (typeof window.orientation === 'number' ? window.orientation : 90);
    return (angle === -90 || angle === 270) ? -1 : 1;
  }

  function applyGyroAngleDeg(deg) {
    state.gyroRawDeg = deg;
    const rel = deg - state.gyroZeroDeg;
    const deadzone = 1.2;
    const absRel = Math.abs(rel);
    let target = 0;
    if (absRel > deadzone) {
      const fullLockDeg = GYRO_LOCK_PRESETS[gyroLockIdx];
      const norm = Math.min(1, (absRel - deadzone) / (fullLockDeg - deadzone));
      // Snappy motorsport response curve: immediate turn-in at small angles!
      const shaped = 0.78 * norm + 0.22 * norm * norm;
      target = (rel < 0 ? -1 : 1) * shaped;
    }
    // Ultra-fast 88% immediate tracking (zero sluggish lag!)
    state.gyroSteer = state.gyroSteer * 0.12 + target * 0.88;
  }

  window.addEventListener('devicemotion', (e) => {
    if (!state.gyroEnabled) return;
    const g = e.accelerationIncludingGravity;
    if (!g || (g.x === null && g.y === null)) return;
    state.gyroGotMotion = true;
    const ax = g.x || 0;
    const ay = g.y || 0;
    const sign = getLandscapeSign();
    const tiltRad = Math.atan2(ay * sign, Math.max(1.2, Math.abs(ax)));
    applyGyroAngleDeg(tiltRad * (180 / Math.PI));
  });

  window.addEventListener('deviceorientation', (e) => {
    if (!state.gyroEnabled || state.gyroGotMotion || e.beta === null) return;
    applyGyroAngleDeg(e.beta * getLandscapeSign());
  });

  btnSens.addEventListener('click', () => {
    gyroLockIdx = (gyroLockIdx + 1) % GYRO_LOCK_PRESETS.length;
    btnSens.textContent = `${GYRO_LOCK_PRESETS[gyroLockIdx]}°`;
    haptic(10);
  });

  btnZero.addEventListener('click', () => {
    state.gyroZeroDeg = state.gyroRawDeg;
    state.gyroSteer = 0;
    haptic(12);
  });

  btnGyro.addEventListener('click', async () => {
    if (!state.gyroEnabled) {
      if (!window.isSecureContext && location.hostname !== 'localhost' && location.hostname !== '127.0.0.1') {
        const httpsUrl = `https://${location.hostname}:4748/`;
        if (confirm(`Gyroscope requires HTTPS.\n\nSwitch to ${httpsUrl} now?`)) location.href = httpsUrl;
        return;
      }
      try {
        if (typeof DeviceMotionEvent !== 'undefined' && typeof DeviceMotionEvent.requestPermission === 'function') {
          const p = await DeviceMotionEvent.requestPermission();
          if (p !== 'granted') { alert('Motion access denied in iOS Safari settings.'); return; }
        }
        if (typeof DeviceOrientationEvent !== 'undefined' && typeof DeviceOrientationEvent.requestPermission === 'function') {
          await DeviceOrientationEvent.requestPermission().catch(() => {});
        }
      } catch (err) {
        alert('Motion sensor error: ' + err.message);
        return;
      }
      state.gyroEnabled = true;
      state.gyroGotMotion = false;
      state.gyroZeroDeg = state.gyroRawDeg;
      state.gyroSteer = 0;
      btnGyro.classList.add('active');
      btnGyro.textContent = 'GYRO ON';
      btnSens.style.display = 'inline-block';
      btnSens.textContent = `${GYRO_LOCK_PRESETS[gyroLockIdx]}°`;
      btnZero.style.display = 'inline-block';
      haptic(14);
    } else {
      state.gyroEnabled = false;
      state.gyroSteer = 0;
      btnGyro.classList.remove('active');
      btnGyro.textContent = 'GYRO';
      btnSens.style.display = 'none';
      btnZero.style.display = 'none';
    }
  });

  btnFs.addEventListener('click', () => {
    if (!document.fullscreenElement && document.documentElement.requestFullscreen) {
      document.documentElement.requestFullscreen().catch(() => {});
    } else if (document.exitFullscreen) {
      document.exitFullscreen().catch(() => {});
    }
  });

  // ---- 4. Floating Circular Analog Steering Disc ----
  let steerPointerId = null;
  function updateTouchSteer(clientX) {
    const r = steerTrack.getBoundingClientRect();
    const norm = ((clientX - r.left) / r.width) * 2 - 1;
    state.touchSteer = Math.max(-1, Math.min(1, norm * 1.15));
  }
  steerTrack.addEventListener('pointerdown', (e) => {
    e.preventDefault();
    steerPointerId = e.pointerId;
    steerTrack.setPointerCapture(e.pointerId);
    state.touchSteerActive = true;
    updateTouchSteer(e.clientX);
    sendFrameNow();
  });
  steerTrack.addEventListener('pointermove', (e) => {
    if (e.pointerId !== steerPointerId) return;
    e.preventDefault();
    updateTouchSteer(e.clientX);
  });
  const endSteer = (e) => {
    if (e.pointerId !== steerPointerId) return;
    steerPointerId = null;
    state.touchSteerActive = false;
    state.touchSteer = 0;
    sendFrameNow();
  };
  steerTrack.addEventListener('pointerup', endSteer);
  steerTrack.addEventListener('pointercancel', endSteer);

  // ---- 5. Floating Sculpted Pill Pedals ----
  document.querySelectorAll('.pedal').forEach((el) => {
    const which = el.dataset.pedal;
    const fillEl = el.querySelector('.pedal-fill');
    let pid = null;

    const updatePedal = (clientY) => {
      const r = el.getBoundingClientRect();
      const frac = 1.0 - (clientY - r.top) / r.height;
      const val = Math.max(0.12, Math.min(1.0, frac * 1.2));
      if (which === 'LT') state.lt = val;
      else state.rt = val;
      fillEl.style.height = `${Math.round(val * 100)}%`;
    };

    el.addEventListener('pointerdown', (e) => {
      e.preventDefault();
      pid = e.pointerId;
      el.setPointerCapture(e.pointerId);
      updatePedal(e.clientY);
      sendFrameNow();
    });
    el.addEventListener('pointermove', (e) => {
      if (e.pointerId !== pid) return;
      e.preventDefault();
      updatePedal(e.clientY);
    });
    const endPedal = (e) => {
      if (e.pointerId !== pid) return;
      pid = null;
      if (which === 'LT') state.lt = 0;
      else state.rt = 0;
      fillEl.style.height = '0%';
      sendFrameNow();
    };
    el.addEventListener('pointerup', endPedal);
    el.addEventListener('pointercancel', endPedal);
  });

  // ---- 6. Multitouch Buttons ----
  document.querySelectorAll('[data-btn]').forEach((el) => {
    const bit = BTN[el.dataset.btn];
    if (!bit) return;
    const activePtrs = new Set();

    el.addEventListener('pointerdown', (e) => {
      e.preventDefault();
      el.setPointerCapture(e.pointerId);
      activePtrs.add(e.pointerId);
      state.buttons |= bit;
      el.classList.add('pressed');
      haptic(10);
      sendFrameNow();
    });
    const release = (e) => {
      if (!activePtrs.delete(e.pointerId)) return;
      if (activePtrs.size === 0) {
        state.buttons &= ~bit;
        el.classList.remove('pressed');
        sendFrameNow();
      }
    };
    el.addEventListener('pointerup', release);
    el.addEventListener('pointercancel', release);
  });

  // ---- 7. 120Hz Binary Frame Packing & Display Sync ----
  function packFrame() {
    state.lx = state.touchSteerActive ? state.touchSteer : (state.gyroEnabled ? state.gyroSteer : 0);
    state.seq = (state.seq + 1) & 0xFFFF;

    frameView.setUint8(0, PACKET_MAGIC);
    frameView.setUint8(1, PKT_STATE);
    frameView.setUint16(2, state.seq, true);
    frameView.setUint16(4, state.buttons, true);
    frameView.setInt16(6, Math.round(state.lx * 32767), true);
    frameView.setInt16(8, 0, true);
    frameView.setInt16(10, 0, true);
    frameView.setInt16(12, 0, true);
    frameView.setUint8(14, Math.round(state.lt * 255));
    frameView.setUint8(15, Math.round(state.rt * 255));
  }

  function sendFrameNow() {
    packFrame();
    if (bleStateChar && !bleBusy) {
      bleBusy = true;
      const fn = bleStateChar.writeValueWithoutResponse
        ? bleStateChar.writeValueWithoutResponse(frameBuf)
        : bleStateChar.writeValue(frameBuf);
      fn.then(() => { sentCount++; bleBusy = false; }).catch(() => { bleBusy = false; });
      return;
    }
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(frameBuf);
      sentCount++;
    }
  }

  function renderLoop() {
    const steer = state.lx;
    steerKnob.style.left = `${50 + steer * 34}%`;
    steerDeg.textContent = `${Math.round(steer * 28)}°`;
    if (steer >= 0) {
      steerFill.style.left = '50%';
      steerFill.style.width = `${steer * 50}%`;
    } else {
      steerFill.style.left = `${50 + steer * 50}%`;
      steerFill.style.width = `${-steer * 50}%`;
    }
    thrPct.textContent = `${Math.round(state.rt * 100)}%`;
    brkPct.textContent = `${Math.round(state.lt * 100)}%`;
    requestAnimationFrame(renderLoop);
  }

  setInterval(sendFrameNow, 8);
  setInterval(() => {
    hzReadout.textContent = `${sentCount} Hz`;
    sentCount = 0;

    pingSeq = (pingSeq + 1) & 0xFFFF;
    pingView.setUint8(0, PACKET_MAGIC);
    pingView.setUint8(1, PKT_PING);
    pingView.setUint16(2, pingSeq, true);
    pingView.setUint16(4, 0, true);
    lastPingSentAt = performance.now();

    if (blePingChar) {
      const fn = blePingChar.writeValueWithoutResponse
        ? blePingChar.writeValueWithoutResponse(pingBuf)
        : blePingChar.writeValue(pingBuf);
      fn.catch(() => {});
    } else if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(pingBuf);
    }
  }, 1000);

  connectWebSocket();
  requestAnimationFrame(renderLoop);
})();
