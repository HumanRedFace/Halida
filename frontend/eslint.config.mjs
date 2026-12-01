import nextCoreWebVitals from "eslint-config-next/core-web-vitals";
import nextTypescript from "eslint-config-next/typescript";

const config = [
  ...nextCoreWebVitals,
  ...nextTypescript,
  {
    rules: {
      "@typescript-eslint/no-explicit-any": "error",
      "@typescript-eslint/consistent-type-imports": "warn",
    },
  },
  {
    /**
     * Kode pihak ketiga, bukan milik proyek ini.
     *
     * `vendor/swarm-rebuild/swarm.js` adalah mesin Swarm Rebuild yang disalin
     * apa adanya (lihat ATRIBUSI.md di sebelahnya). Ia sengaja TIDAK diubah
     * satu baris pun supaya perilakunya tetap sama dengan yang diuji di repo
     * asal — dan rute `/api/swarm` memeriksa SHA-256-nya, jadi menyuntingnya
     * untuk menyenangkan linter justru akan merusak jaminan itu.
     *
     * Dilintasi atau tidak, isinya tetap sama; yang berbeda hanya apakah 11
     * peringatan gaya penulisan orang lain ikut menutupi temuan kode kita.
     */
    ignores: [
      ".next/**",
      "node_modules/**",
      "next-env.d.ts",
      "vendor/**",
    ],
  },
];

export default config;
