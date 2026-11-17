#!/usr/bin/env python3
"""Static comparison of the three Java implementations (v1 port, v2 port, 1chz reference).
Counts main/test Java files and lines, @Test methods, Rails-mechanism markers and
Spring-idiom markers. Usage: static_metrics.py > static.json"""
import json, os, re, sys

SYSTEMS = {
    "v1": "/home/user/run/v1-worktree/ports/conduit-spring33",
    "v2": "/home/user/run/v2-worktree/ports/conduit-spring33-v2",
    "v3": "/home/user/derive-spec/ports/conduit-spring33-v3",
    "ref": "/home/user/refs/1chz/realworld-java21-springboot3",
}
RAILS = {
    "RAILS_* env vars": r"RAILS_[A-Z_]+",
    "Ruby/Rails emulation classes": r"\b(StrongParams|RubyInteger|LegacyServerError|Parameterize|RailsTime|RailsEnvProfile)\b",
    "'.json' suffix routes": r"\.\{format",
    "Ruby exception text": r"wrong number of arguments|undefined method|can't convert|nil:NilClass",
    "hand-built SQL strings": r"NamedParameterJdbcTemplate|JdbcTemplate",
}
SPRING = {
    "@RestControllerAdvice/@ControllerAdvice": r"@(Rest)?ControllerAdvice",
    "oauth2 resource server / Nimbus": r"NimbusJwt|oauth2ResourceServer|JwtAuthenticationConverter",
    "@AuthenticationPrincipal": r"@AuthenticationPrincipal",
    "record DTOs": r"\brecord\s+\w+(Request|Response|View|Params)\b",
    "@Valid / Bean Validation": r"@Valid\b|@NotBlank|@NotNull|@AssertTrue",
    "Spring Data Specification": r"\bSpecification<",
    "Pageable/PageRequest": r"\bPageable\b|PageRequest",
    "@ConfigurationProperties": r"@ConfigurationProperties",
    "@EntityGraph / fetch join": r"@EntityGraph|join fetch|JOIN FETCH",
}

def java_files(root, part):
    out = []
    for d, dirs, files in os.walk(root):
        dirs[:] = [x for x in dirs if x not in ("build", ".gradle", "node_modules")]
        if f"/src/{part}/" not in d + "/":
            continue
        out += [os.path.join(d, f) for f in files if f.endswith(".java")]
    return out

res = {}
for name, root in SYSTEMS.items():
    main, test = java_files(root, "main"), java_files(root, "test")
    text = {p: open(p, errors="replace").read() for p in main}
    ttext = "".join(open(p, errors="replace").read() for p in test)
    alltext = "\n".join(text.values())
    res[name] = {
        "main_files": len(main), "main_lines": sum(t.count("\n") for t in text.values()),
        "test_files": len(test), "test_lines": ttext.count("\n"), "test_methods": len(re.findall(r"@Test\b|@ParameterizedTest\b", ttext)),
        "rails": {k: len(re.findall(v, alltext)) for k, v in RAILS.items()},
        "spring": {k: len(re.findall(v, alltext)) for k, v in SPRING.items()},
        "modules": sorted({(("/" + p[len(root)+1:]).split("/src/")[0].lstrip("/") or ".") for p in main}),
    }
json.dump(res, sys.stdout, indent=1)
