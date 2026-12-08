import { describe, expect, it } from "vitest";

import { absoluteUrl, metaDescription, serializeJsonLd } from "@/lib/seo";

describe("serializeJsonLd (XSS-safe JSON-LD)", () => {
  const hostile = {
    title: "</script><script>alert(document.cookie)</script>",
    amp: "Tom & Jerry <b>",
    separators: `line${String.fromCharCode(0x2028)}para${String.fromCharCode(0x2029)}end`,
  };

  it("contains no character that could close the script tag", () => {
    const out = serializeJsonLd(hostile);
    expect(out).not.toMatch(/[<>&]/);
    expect(out).not.toContain(String.fromCharCode(0x2028));
    expect(out).not.toContain(String.fromCharCode(0x2029));
  });

  it("still parses back to exactly the same data", () => {
    expect(JSON.parse(serializeJsonLd(hostile))).toEqual(hostile);
  });
});

describe("metaDescription", () => {
  it("collapses whitespace", () => {
    expect(metaDescription("  a\n\n b\t c ")).toBe("a b c");
  });

  it("cuts long text at a word boundary with an ellipsis", () => {
    const out = metaDescription("word ".repeat(100), 50);
    expect(out.length).toBeLessThanOrEqual(50);
    expect(out.endsWith("…")).toBe(true);
    expect(out).not.toMatch(/wor…$/);
  });
});

describe("absoluteUrl", () => {
  it("joins site URL and path with exactly one slash", () => {
    expect(absoluteUrl("/problems/x")).toMatch(/^https?:\/\/[^/]+\/problems\/x$/);
    expect(absoluteUrl("problems/x")).toMatch(/[^/]\/problems\/x$/);
  });
});
