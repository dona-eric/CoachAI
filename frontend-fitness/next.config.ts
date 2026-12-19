import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Permet d'importer framer-motion correctement
  transpilePackages: [],

  // Illustrations des exercices et trophées, servies par Wger.
  images: {
    remotePatterns: [new URL('https://wger.de/media/**'), new URL('https://wger.de/static/**')],
  },
  
  // Headers de sécurité
  async headers() {
    return [
      {
        source: '/(.*)',
        headers: [
          { key: 'X-Frame-Options', value: 'DENY' },
          { key: 'X-Content-Type-Options', value: 'nosniff' },
        ],
      },
    ];
  },
};

export default nextConfig;
