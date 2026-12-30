# geomesh

The spec of the Arrow extension type `bedrock.geomesh`, for people who write or read 3D meshes with a CRS. There is no package. `docs/` is a Starlight website, and the spec is its page `docs/src/content/docs/spec.md`.

## Checks

- Run the code blocks of `docs/src/content/docs/use/` when they change.
- Website: `cd docs && pnpm install && pnpm dev`, at http://localhost:4321/geomesh/. `pnpm build` also fails on a broken internal link.
- Look at an example's page after a change to it. `pnpm dev` copies `examples/` when it starts, so start it again.

## Rules

- The viewer pages in `examples/` are plain HTML that anyone can copy: no build step, and they also work with `python -m http.server`.
- Example pages read a table with a geomesh column directly, without an export in between.
- Examples and the scripts to copy don't depend on bimpolars or kijkdoos, except where kijkdoos is one of the viewers.
- Every script lists its own dependencies, so `uv run <script>` is enough.
- Use the terms in [GLOSSARY.md](GLOSSARY.md) in code, docs and commits, and add a term there only once its meaning is settled.
- Keep the README and this file concise: a line goes in when a reader needs it and can't see it in the code.
