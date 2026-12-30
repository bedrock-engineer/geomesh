// @ts-check
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { unified } from "@astrojs/markdown-remark";
import starlight from "@astrojs/starlight";
import { defineConfig } from "astro/config";
import starlightLinksValidator from "starlight-links-validator";
import { visit } from "unist-util-visit";

const BASE = "/geomesh";
const REPO = "https://github.com/bedrock-engineer/geomesh";
const fromHere = (file) => fileURLToPath(new URL(file, import.meta.url));

// The viewer pages stay plain HTML files that anyone can copy, so the website serves them as they are.
fs.rmSync(fromHere("./public"), { recursive: true, force: true });
fs.cpSync(fromHere("../examples"), fromHere("./public/examples"), {
  recursive: true,
  filter: (file) => !/\.(py|md)$|__pycache__/.test(file),
});
fs.copyFileSync(fromHere("../geomesh.js"), fromHere("./public/geomesh.js"));
fs.copyFileSync(fromHere("./src/assets/bedrock.svg"), fromHere("./public/favicon.svg"));

// Pages link to each other as files ([The rules](spec.md#rules)), which also works on GitHub.
// This turns those links into the site's URLs.
const pages = fromHere("./src/content/docs/");
const remarkFileLinks = () => (tree, file) =>
  visit(tree, "link", (node) => {
    const [target, anchor] = node.url.split("#");
    if (/^[a-z]+:/.test(target) || !/\.mdx?$/.test(target)) return;
    const page = path.relative(pages, path.resolve(path.dirname(file.path), target));
    const slug = page.replaceAll(path.sep, "/").replace(/(^|\/)index\.mdx?$|\.mdx?$/, "$1");
    node.url = `${BASE}/${slug}${slug && !slug.endsWith("/") ? "/" : ""}${anchor ? `#${anchor}` : ""}`;
  });

export default defineConfig({
  // GitHub Pages, deployed by .github/workflows/pages.yml
  site: "https://bedrock-engineer.github.io",
  base: BASE,
  markdown: { processor: unified({ remarkPlugins: [remarkFileLinks] }) },
  integrations: [
    starlight({
      title: "geomesh",
      description: "A 3D mesh with a CRS, as a column type for Arrow and Parquet.",
      logo: { src: "./src/assets/bedrock.svg", alt: "" },
      customCss: [
        "@fontsource/ibm-plex-sans/400.css",
        "@fontsource/ibm-plex-sans/400-italic.css",
        "@fontsource/ibm-plex-sans/600.css",
        "@fontsource/ibm-plex-sans/700.css",
        "@fontsource/ibm-plex-mono/400.css",
        "./src/styles/geomesh.css",
      ],
      plugins: [starlightLinksValidator()],
      social: [{ icon: "github", label: "GitHub", href: REPO }],
      editLink: { baseUrl: `${REPO}/edit/main/docs/` },
      sidebar: [
        { label: "Specification", slug: "spec" },
        {
          label: "Examples",
          items: [
            { label: "3D BAG buildings", slug: "examples/3d-bag" },
            { label: "Telescope dish", slug: "examples/telescope-dish" },
          ],
        },
        {
          label: "Use it",
          items: ["use/write-and-read", "use/show-in-a-web-page", "use/export"],
        },
      ],
    }),
  ],
});
