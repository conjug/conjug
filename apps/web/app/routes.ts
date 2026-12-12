import { type RouteConfig, index, route } from "@react-router/dev/routes";

export default [
  index("routes/home.tsx"),
  route("robots.txt", "routes/robots.ts"),
  route("sitemap.xml", "routes/sitemap.ts"),
  route("conjugaison/:languageTag/:identifier", "routes/lexeme.tsx"),
] satisfies RouteConfig;
