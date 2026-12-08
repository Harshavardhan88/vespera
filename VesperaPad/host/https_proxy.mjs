// Zero-dependency HTTPS + WSS TLS reverse proxy for VesperaPad (port 4748 -> 127.0.0.1:4747)
// Required by iOS Safari & Android Chrome for DeviceMotion/DeviceOrientation Gyroscope & WebBluetooth!
import fs from 'node:fs';
import tls from 'node:tls';
import net from 'node:net';
import path from 'node:path';

const pfxPath = process.argv[2] || path.join('V:', 'VesperaPad', 'certs', 'vesperapad.pfx');
const tlsPort = parseInt(process.argv[3] || '4748', 10);
const backendPort = parseInt(process.argv[4] || '4747', 10);
const passphrase = process.argv[5] || 'vesperapad';

if (!fs.existsSync(pfxPath)) {
  console.error('[HTTPS] Missing PFX cert:', pfxPath);
  process.exit(1);
}

const server = tls.createServer(
  { pfx: fs.readFileSync(pfxPath), passphrase },
  (clientSock) => {
    clientSock.setNoDelay(true);
    const upstream = net.connect({ host: '127.0.0.1', port: backendPort }, () => {
      upstream.setNoDelay(true);
      clientSock.pipe(upstream);
      upstream.pipe(clientSock);
    });
    const cleanup = () => {
      clientSock.destroy();
      upstream.destroy();
    };
    clientSock.on('error', cleanup);
    upstream.on('error', cleanup);
  }
);

server.listen(tlsPort, '0.0.0.0', () => {
  console.log(`[HTTPS/WSS] Active on port ${tlsPort} -> 127.0.0.1:${backendPort} (Unlocks iOS & Android Gyroscope + WebBluetooth)`);
});

process.on('SIGINT', () => { server.close(); process.exit(0); });
process.on('SIGTERM', () => { server.close(); process.exit(0); });
