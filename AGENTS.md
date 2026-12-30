# geomesh

The spec of the Arrow extension type `bedrock.geomesh`, for people who write or read 3D meshes with a CRS. There is no package: the README is the spec, and GitHub Pages shows it as the home page.

## Checks

- Run the code blocks of the README when they change.
- Serve the repo with `python -m http.server` and look at an example's page after a change to it.

## Rules

- Example pages read a table with a geomesh column directly, without an export in between.
- Examples and the scripts to copy don't depend on bimpolars or kijkdoos, except where kijkdoos is one of the viewers.
- Every script lists its own dependencies, so `uv run <script>` is enough.
- Use the terms in [GLOSSARY.md](GLOSSARY.md) in code, docs and commits, and add a term there only once its meaning is settled.
- Keep the README and this file concise: a line goes in when a reader needs it and can't see it in the code.
