import type { NextConfig } from "next";
// Cho phép mở bản chạy thử từ điện thoại cùng mạng (hotspot / wifi).
const nextConfig: NextConfig = { allowedDevOrigins: ["172.20.10.*", "192.168.*.*"] };
export default nextConfig;
