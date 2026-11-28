// Rendu Markdown de l'interface face à des charges XSS : rien d'exécutable ne doit sortir de markdown().
// Lancé par tests/test_xss_markdown.py (node requis) : node tests/js/xss_markdown.js apps/api/static/app.js
"use strict";
const fs = require("fs");
const src = fs.readFileSync(process.argv[2], "utf8").split(String.fromCharCode(13)).join("");
const grab = (name) => {
  const start = src.indexOf(`function ${name}(`);
  return src.slice(start, src.indexOf("\n}\n", start) + 3);
};
const markdown = new Function(grab("esc") + grab("inline") + grab("markdown") + "return markdown;")(); // fonctions pures, sans DOM

const charges = [
  "<img src=x onerror=alert(1)>",
  "[clic](javascript:alert(1))",
  '[x](https://a.tn/"onmouseover="alert(1))',
  "| <script>alert(1)</script> | b |\n|---|---|\n| c | d |",
  "**<svg onload=alert(1)>**",
  "`<iframe src=//x>`",
  '- <a href="javascript:alert(1)">x</a>',
  "_<b onclick=alert(1)>x</b>_",
  "# <style>*{}</style>",
];
const AUTORISES = /^\/?(p|br|strong|em|code|ul|ol|li|h4|table|thead|tbody|tr|th|td)$/;
let ko = 0;
for (const c of charges) {
  const h = markdown(c);
  for (const m of h.matchAll(/<\/?([a-z0-9]+)([^>]*)>/gi)) {
    const tag = m[1].toLowerCase();
    const okLien = tag === "a" && /^ href="https?:\/\/[^"]*" target="_blank" rel="noopener noreferrer"$/.test(m[2]);
    const okTag = AUTORISES.test(tag) && !/\son\w+=/i.test(m[2]) && (m[2] === "" || /^ scope="col"$/.test(m[2]));
    if (!okLien && !okTag && !m[0].startsWith("</")) { ko++; console.log("KO", JSON.stringify(c), "=>", h); }
  }
}
console.log(ko ? `${ko} échec(s)` : `${charges.length} charges neutralisées`);
process.exit(ko ? 1 : 0);
