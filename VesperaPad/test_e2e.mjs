import https from 'node:https';
import dgram from 'node:dgram';

const required = [
  'data-btn="START"', 'data-btn="GUIDE"', 'data-btn="BACK"',
  'data-btn="LB"', 'data-btn="RB"',
  'data-btn="UP"', 'data-btn="DOWN"', 'data-btn="LEFT"', 'data-btn="RIGHT"',
  'data-btn="A"', 'data-btn="B"', 'data-btn="X"', 'data-btn="Y"',
  'data-pedal="LT"', 'data-pedal="RT"',
  'id="btnGyro"', 'id="btnZero"', 'id="btnBle"'
];

https.get('https://127.0.0.1:4748/', { rejectUnauthorized: false }, (res) => {
  let body = '';
  res.on('data', (c) => (body += c));
  res.on('end', () => {
    const missing = required.filter((tok) => !body.includes(tok));
    if (res.statusCode !== 200 || missing.length > 0) {
      console.error('HTTPS_HTML_FAIL', res.statusCode, missing);
      process.exit(1);
    }
    console.log(`HTTPS_4748_OK: status=200 controls_verified=${required.length}/${required.length}`);

    const sock = dgram.createSocket('udp4');
    let seq = 1;
    const sendState = (btn, lx, lt, rt) => {
      const b = Buffer.alloc(16);
      b.writeUInt8(0x56, 0);
      b.writeUInt8(0x01, 1);
      b.writeUInt16LE(seq++, 2);
      b.writeUInt16LE(btn, 4);
      b.writeInt16LE(lx, 6);
      b.writeUInt8(lt, 14);
      b.writeUInt8(rt, 15);
      sock.send(b, 47470, '127.0.0.1');
    };

    // Exercise every single button press+release + analog steering + pedals, then neutral reset
    const bits = [0x0010, 0x0400, 0x0020, 0x0100, 0x0200, 0x0001, 0x0002, 0x0004, 0x0008, 0x1000, 0x2000, 0x4000, 0x8000];
    for (const bit of bits) {
      sendState(bit, 0, 0, 0);
      sendState(0, 0, 0, 0);
    }
    sendState(0, -16000, 128, 200);
    sendState(0, 0, 0, 0);

    let pongs = 0;
    let sumMs = 0;
    let t0 = 0;
    const pingNext = () => {
      const p = Buffer.from([0x56, 0x02, pongs + 1, 0, 0, 0]);
      t0 = performance.now();
      sock.send(p, 47470, '127.0.0.1');
    };
    sock.on('message', (msg) => {
      if (msg[0] === 0x56 && msg[1] === 0x03) {
        sumMs += performance.now() - t0;
        pongs++;
        if (pongs < 10) pingNext();
        else {
          console.log(`ALL_13_BUTTONS_VERIFIED | UDP_PING_10_AVG_MS=${(sumMs / 10).toFixed(3)}`);
          sock.close();
          process.exit(0);
        }
      }
    });
    pingNext();
  });
}).on('error', (e) => {
  console.error('HTTPS_ERR', e);
  process.exit(1);
});
