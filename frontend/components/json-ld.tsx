import { serializeJsonLd } from "@/lib/seo";

/**
 * Structured data (schema.org) for search engines. This is the ONLY place in the app that uses
 * dangerouslySetInnerHTML: a JSON-LD <script> cannot be rendered as a normal React child
 * (React would HTML-escape it and break the JSON). Safety comes from serializeJsonLd(), which
 * escapes every character that could close the script tag. The script is a data block
 * (type="application/ld+json"): browsers never execute it. See docs/DECISIONS.md.
 */
export function JsonLd({ data }: { data: object }) {
  return (
    <script
      type="application/ld+json"
      dangerouslySetInnerHTML={{ __html: serializeJsonLd(data) }}
    />
  );
}
