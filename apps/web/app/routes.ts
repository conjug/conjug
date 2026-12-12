import { type RouteConfig, index, route } from "@react-router/dev/routes";

export default [
  index("routes/home.tsx"),
  route("conjugaison/:languageTag/:identifier", "routes/lexeme.tsx"),
] satisfies RouteConfig;
