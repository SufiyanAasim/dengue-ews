import katex from "katex";
import "katex/dist/katex.min.css";

export function KatexBlock({
  tex,
  display = true,
  bare = false,
}: {
  tex: string;
  display?: boolean;
  bare?: boolean;
}) {
  const html = katex.renderToString(tex, {
    displayMode: display,
    throwOnError: false,
  });
  return (
    <div
      className={bare ? "overflow-x-auto text-sm" : "glass overflow-x-auto px-3 py-2 text-sm"}
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}
