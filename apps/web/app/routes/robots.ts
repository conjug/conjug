export const ROBOTS_TEXT = `User-agent: *
Allow: /
Sitemap: https://conjug.fr/sitemap.xml
`;

export function loader() {
  return new Response(ROBOTS_TEXT, {
    headers: {
      "Cache-Control": "public, max-age=86400",
      "Content-Type": "text/plain; charset=utf-8",
    },
  });
}
