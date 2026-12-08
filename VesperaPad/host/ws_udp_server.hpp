#pragma once

#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <winsock2.h>
#include <ws2tcpip.h>
#include <windows.h>
#include <wincrypt.h>
#include <atomic>
#include <cstdint>
#include <cstring>
#include <fstream>
#include <functional>
#include <sstream>
#include <string>
#include <thread>
#include <vector>
#include "protocol.hpp"

#pragma comment(lib, "ws2_32.lib")
#pragma comment(lib, "advapi32.lib")
#pragma comment(lib, "crypt32.lib")

namespace vesperapad {

inline std::string compute_ws_accept_key(const std::string& client_key) {
    const std::string combined = client_key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11";
    HCRYPTPROV hProv = 0;
    HCRYPTHASH hHash = 0;
    BYTE sha1[20]{};
    DWORD sha1Len = sizeof(sha1);

    if (CryptAcquireContextA(&hProv, nullptr, nullptr, PROV_RSA_FULL, CRYPT_VERIFYCONTEXT)) {
        if (CryptCreateHash(hProv, CALG_SHA1, 0, 0, &hHash)) {
            CryptHashData(hHash, reinterpret_cast<const BYTE*>(combined.data()), static_cast<DWORD>(combined.size()), 0);
            CryptGetHashParam(hHash, HP_HASHVAL, sha1, &sha1Len, 0);
            CryptDestroyHash(hHash);
        }
        CryptReleaseContext(hProv, 0);
    }

    DWORD b64Len = 0;
    CryptBinaryToStringA(sha1, sha1Len, CRYPT_STRING_BASE64 | CRYPT_STRING_NOCRLF, nullptr, &b64Len);
    std::string out(b64Len, '\0');
    CryptBinaryToStringA(sha1, sha1Len, CRYPT_STRING_BASE64 | CRYPT_STRING_NOCRLF, out.data(), &b64Len);
    if (!out.empty() && out.back() == '\0') out.pop_back();
    return out;
}

inline std::string read_file_bytes(const std::string& path) {
    std::ifstream f(path, std::ios::binary);
    if (!f) return {};
    std::ostringstream ss;
    ss << f.rdbuf();
    return ss.str();
}

inline const char* guess_mime(const std::string& path) {
    if (path.size() >= 5 && path.compare(path.size() - 5, 5, ".html") == 0) return "text/html; charset=utf-8";
    if (path.size() >= 4 && path.compare(path.size() - 4, 4, ".css") == 0)  return "text/css; charset=utf-8";
    if (path.size() >= 3 && path.compare(path.size() - 3, 3, ".js") == 0)   return "application/javascript; charset=utf-8";
    if (path.size() >= 5 && path.compare(path.size() - 5, 5, ".json") == 0) return "application/json; charset=utf-8";
    if (path.size() >= 4 && path.compare(path.size() - 4, 4, ".svg") == 0)  return "image/svg+xml";
    return "application/octet-stream";
}

class LowLatencyNetServer {
public:
    using StateCallback = std::function<void(const GamepadState&, TransportKind)>;

    bool start(uint16_t http_ws_port, uint16_t udp_port, std::string web_root, StateCallback on_state) {
        web_root_ = std::move(web_root);
        on_state_ = std::move(on_state);
        running_.store(true);

        // 1. Bind TCP HTTP + Binary WebSocket listener
        tcp_sock_ = socket(AF_INET, SOCK_STREAM, IPPROTO_TCP);
        if (tcp_sock_ == INVALID_SOCKET) return false;
        int reuse = 1;
        setsockopt(tcp_sock_, SOL_SOCKET, SO_REUSEADDR, reinterpret_cast<const char*>(&reuse), sizeof(reuse));

        sockaddr_in addr{};
        addr.sin_family = AF_INET;
        addr.sin_addr.s_addr = INADDR_ANY;
        addr.sin_port = htons(http_ws_port);
        if (bind(tcp_sock_, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) == SOCKET_ERROR) {
            closesocket(tcp_sock_);
            tcp_sock_ = INVALID_SOCKET;
            return false;
        }
        if (listen(tcp_sock_, 8) == SOCKET_ERROR) {
            closesocket(tcp_sock_);
            tcp_sock_ = INVALID_SOCKET;
            return false;
        }

        // 2. Bind Raw UDP 16-byte Gamepad listener (lowest-possible 1ms wireless ping!)
        udp_sock_ = socket(AF_INET, SOCK_DGRAM, IPPROTO_UDP);
        if (udp_sock_ != INVALID_SOCKET) {
            setsockopt(udp_sock_, SOL_SOCKET, SO_REUSEADDR, reinterpret_cast<const char*>(&reuse), sizeof(reuse));
            sockaddr_in uaddr{};
            uaddr.sin_family = AF_INET;
            uaddr.sin_addr.s_addr = INADDR_ANY;
            uaddr.sin_port = htons(udp_port);
            if (bind(udp_sock_, reinterpret_cast<sockaddr*>(&uaddr), sizeof(uaddr)) == SOCKET_ERROR) {
                closesocket(udp_sock_);
                udp_sock_ = INVALID_SOCKET;
            }
        }

        tcp_thread_ = std::thread([this]() { accept_loop(); });
        if (udp_sock_ != INVALID_SOCKET) {
            udp_thread_ = std::thread([this]() { udp_loop(); });
        }
        return true;
    }

    void stop() {
        if (!running_.exchange(false)) return;
        if (tcp_sock_ != INVALID_SOCKET) { closesocket(tcp_sock_); tcp_sock_ = INVALID_SOCKET; }
        if (udp_sock_ != INVALID_SOCKET) { closesocket(udp_sock_); udp_sock_ = INVALID_SOCKET; }
        if (tcp_thread_.joinable()) tcp_thread_.join();
        if (udp_thread_.joinable()) udp_thread_.join();
    }

private:
    void udp_loop() {
        uint8_t buf[64];
        sockaddr_in from{};
        int fromLen = sizeof(from);
        while (running_.load()) {
            fromLen = sizeof(from);
            int n = recvfrom(udp_sock_, reinterpret_cast<char*>(buf), sizeof(buf), 0, reinterpret_cast<sockaddr*>(&from), &fromLen);
            if (n <= 0) break;
            if (n >= 2 && buf[0] == PACKET_MAGIC && buf[1] == PKT_TYPE_PING) {
                buf[1] = PKT_TYPE_PONG;
                sendto(udp_sock_, reinterpret_cast<const char*>(buf), n, 0, reinterpret_cast<const sockaddr*>(&from), fromLen);
                continue;
            }
            GamepadState st{};
            if (decode_state_packet(buf, static_cast<size_t>(n), st) && on_state_) {
                on_state_(st, TransportKind::Udp);
            }
        }
    }

    void accept_loop() {
        while (running_.load()) {
            sockaddr_in cli{};
            int cliLen = sizeof(cli);
            SOCKET s = accept(tcp_sock_, reinterpret_cast<sockaddr*>(&cli), &cliLen);
            if (s == INVALID_SOCKET) break;
            // Disable Nagle's algorithm so every 16-byte WebSocket packet flushes immediately (<1ms LAN)!
            int nodelay = 1;
            setsockopt(s, IPPROTO_TCP, TCP_NODELAY, reinterpret_cast<const char*>(&nodelay), sizeof(nodelay));
            DWORD tv = 5000;
            setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, reinterpret_cast<const char*>(&tv), sizeof(tv));
            std::thread(&LowLatencyNetServer::handle_client, this, s).detach();
        }
    }

    static bool recv_exact(SOCKET s, uint8_t* dst, size_t len) {
        size_t got = 0;
        while (got < len) {
            int n = recv(s, reinterpret_cast<char*>(dst + got), static_cast<int>(len - got), 0);
            if (n <= 0) return false;
            got += static_cast<size_t>(n);
        }
        return true;
    }

    static void send_ws_binary(SOCKET s, const uint8_t* payload, size_t len) {
        if (len > 125) return;
        uint8_t frame[130];
        frame[0] = 0x82; // FIN + Binary opcode
        frame[1] = static_cast<uint8_t>(len);
        std::memcpy(frame + 2, payload, len);
        send(s, reinterpret_cast<const char*>(frame), static_cast<int>(2 + len), 0);
    }

    void handle_client(SOCKET s) {
        char reqBuf[4096]{};
        int n = recv(s, reqBuf, sizeof(reqBuf) - 1, 0);
        if (n <= 0) { closesocket(s); return; }

        std::string req(reqBuf, static_cast<size_t>(n));
        std::string method, path;
        {
            std::istringstream iss(req);
            iss >> method >> path;
        }

        // Check for WebSocket upgrade (/ws)
        auto find_header = [&](const char* name) -> std::string {
            std::string key = std::string(name) + ":";
            auto pos = req.find(key);
            if (pos == std::string::npos) return {};
            pos += key.size();
            while (pos < req.size() && (req[pos] == ' ' || req[pos] == '\t')) ++pos;
            auto end = req.find("\r\n", pos);
            return (end == std::string::npos) ? req.substr(pos) : req.substr(pos, end - pos);
        };

        std::string wsKey = find_header("Sec-WebSocket-Key");
        if (!wsKey.empty()) {
            std::string acceptKey = compute_ws_accept_key(wsKey);
            std::string resp =
                "HTTP/1.1 101 Switching Protocols\r\n"
                "Upgrade: websocket\r\n"
                "Connection: Upgrade\r\n"
                "Sec-WebSocket-Accept: " + acceptKey + "\r\n\r\n";
            send(s, resp.data(), static_cast<int>(resp.size()), 0);

            // Long timeout on active WebSocket controller session
            DWORD wsTimeout = 30000;
            setsockopt(s, SOL_SOCKET, SO_RCVTIMEO, reinterpret_cast<const char*>(&wsTimeout), sizeof(wsTimeout));

            while (running_.load()) {
                uint8_t hdr[2];
                if (!recv_exact(s, hdr, 2)) break;
                const uint8_t opcode = hdr[0] & 0x0F;
                const bool masked = (hdr[1] & 0x80) != 0;
                uint64_t plen = hdr[1] & 0x7F;
                if (plen == 126) {
                    uint8_t ext[2];
                    if (!recv_exact(s, ext, 2)) break;
                    plen = (static_cast<uint64_t>(ext[0]) << 8) | ext[1];
                } else if (plen == 127) {
                    break; // Reject oversized frames
                }
                uint8_t mask[4]{};
                if (masked && !recv_exact(s, mask, 4)) break;
                if (plen > 256) break;

                uint8_t payload[256]{};
                if (plen > 0 && !recv_exact(s, payload, static_cast<size_t>(plen))) break;
                if (masked) {
                    for (size_t i = 0; i < plen; ++i) payload[i] ^= mask[i & 3];
                }

                if (opcode == 0x08) break; // Close
                if (opcode == 0x09) {      // WS Ping -> Pong
                    uint8_t pong[130];
                    pong[0] = 0x8A;
                    pong[1] = static_cast<uint8_t>(plen);
                    if (plen > 0) std::memcpy(pong + 2, payload, static_cast<size_t>(plen));
                    send(s, reinterpret_cast<const char*>(pong), static_cast<int>(2 + plen), 0);
                    continue;
                }
                if (opcode == 0x02 && plen >= 2 && payload[0] == PACKET_MAGIC) {
                    if (payload[1] == PKT_TYPE_PING && plen <= 16) {
                        payload[1] = PKT_TYPE_PONG;
                        send_ws_binary(s, payload, static_cast<size_t>(plen));
                    } else if (payload[1] == PKT_TYPE_STATE && plen >= PACKET_SIZE) {
                        GamepadState st{};
                        if (decode_state_packet(payload, static_cast<size_t>(plen), st) && on_state_) {
                            on_state_(st, TransportKind::WebSocket);
                        }
                    }
                }
            }
            closesocket(s);
            return;
        }

        // Static HTTP file serving for the Racing Controller PWA
        if (path == "/" || path.empty()) path = "/index.html";
        auto qpos = path.find('?');
        if (qpos != std::string::npos) path = path.substr(0, qpos);
        if (path.find("..") != std::string::npos) {
            const char* forb = "HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n";
            send(s, forb, static_cast<int>(std::strlen(forb)), 0);
            closesocket(s);
            return;
        }

        std::string fullPath = web_root_ + path;
        std::string body = read_file_bytes(fullPath);
        if (body.empty()) {
            const char* nf = "HTTP/1.1 404 Not Found\r\nContent-Length: 9\r\nConnection: close\r\n\r\nNot Found";
            send(s, nf, static_cast<int>(std::strlen(nf)), 0);
        } else {
            std::ostringstream oss;
            oss << "HTTP/1.1 200 OK\r\n"
                << "Content-Type: " << guess_mime(fullPath) << "\r\n"
                << "Content-Length: " << body.size() << "\r\n"
                << "Cache-Control: no-store\r\n"
                << "Connection: close\r\n\r\n";
            std::string hdrStr = oss.str();
            send(s, hdrStr.data(), static_cast<int>(hdrStr.size()), 0);
            send(s, body.data(), static_cast<int>(body.size()), 0);
        }
        closesocket(s);
    }

    std::string web_root_;
    StateCallback on_state_;
    std::atomic<bool> running_{ false };
    SOCKET tcp_sock_ = INVALID_SOCKET;
    SOCKET udp_sock_ = INVALID_SOCKET;
    std::thread tcp_thread_;
    std::thread udp_thread_;
};

} // namespace vesperapad
