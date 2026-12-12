import { describe, expect, it } from "vitest";

import { loader, ROBOTS_TEXT } from "./robots";

describe("robots resource", () => {
  it("advertises the canonical sitemap", async () => {
    const response = loader();

    expect(response.headers.get("content-type")).toBe(
      "text/plain; charset=utf-8",
    );
    await expect(response.text()).resolves.toBe(ROBOTS_TEXT);
    expect(ROBOTS_TEXT).toContain("Sitemap: https://conjug.fr/sitemap.xml");
  });
});
