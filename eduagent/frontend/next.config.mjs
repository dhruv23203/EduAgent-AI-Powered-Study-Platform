/** The site is exported as static files that the API server serves, so production is one service. */
const production = process.env.NODE_ENV === "production";

export default {
  trailingSlash: true,
  skipTrailingSlashRedirect: true,
  ...(production
    ? { output: "export" }
    : { rewrites: async () => [{ source: "/api/:path*", destination: `${process.env.API_URL || "http://127.0.0.1:8000"}/api/:path*` }] }),
};
