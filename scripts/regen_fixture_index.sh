#!/bin/bash
# Regenerate the checked-in Joern exports for tests/fixtures/shop-legacy.
# Runs both frontends directly (joern-parse silently drops --exclude-regex for JSSRC).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
JOERN="${JOERN_HOME:-$HOME/bin/joern/joern-cli}"
FIXTURE="$ROOT/tests/fixtures/shop-legacy"
OUT="$ROOT/tests/fixtures/shop-legacy-index"
mkdir -p "$OUT/.cpg"

"$JOERN/frontends/javasrc2cpg/bin/javasrc2cpg" "$FIXTURE" -o "$OUT/.cpg/java.cpg.bin" \
  --fetch-dependencies --delombok-mode no-delombok --exclude-regex '.*/src/test/.*' > /dev/null
"$JOERN/frontends/jssrc2cpg/bin/jssrc2cpg" "$FIXTURE" -o "$OUT/.cpg/js.cpg.bin" \
  --exclude-regex '.*(node_modules|/target/|\.min\.js).*' > /dev/null

cd "$OUT/.cpg"  # export writes an empty ./workspace dir in the cwd
"$JOERN/joern" --script "$ROOT/src/derive_spec/joern/scripts/export_all.sc" \
  --param cpgFile="$OUT/.cpg/java.cpg.bin" --param out="$OUT/java.raw.json" | grep 'derive-spec export'
"$JOERN/joern" --script "$ROOT/src/derive_spec/joern/scripts/export_all.sc" \
  --param cpgFile="$OUT/.cpg/js.cpg.bin" --param out="$OUT/js.raw.json" | grep 'derive-spec export'
rm -rf workspace
echo "wrote $OUT/{java,js}.raw.json"

# Merge the Python extractor layers (Spring XML, views, PL/SQL, Kettle, Jasper, properties) into index.json.
uv run --project "$ROOT" python - "$FIXTURE" "$OUT" <<'PYEOF'
import json, sys
from pathlib import Path
from derive_spec.extract import run_all
from derive_spec.index import Index, joern_java, joern_js
root, out = Path(sys.argv[1]), Path(sys.argv[2])
merged = Index()
merged.add(joern_java.normalize(json.load(open(out / "java.raw.json")), root))
merged.add(joern_js.normalize(json.load(open(out / "js.raw.json")), root))
merged.add(run_all(root))
from derive_spec.index.link import link
merged = link(merged, root)
merged.save(out / "index.json")
print(f"index.json: {len(merged.symbols)} symbols, {len(merged.entrypoints)} entry points, {len(merged.edges)} edges")
PYEOF
