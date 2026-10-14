from derive_spec.index.source import block_end, statement_end

JAVA = [
    "class A {",  # 1
    "    void go() {",  # 2
    '        String s = "a}{b;";',  # 3
    "        /* } */ int x = 1;",  # 4
    "    }",  # 5
    "    static final int N = 3;",  # 6
    "}",  # 7
]


def test_block_end_skips_strings_and_comments():
    assert block_end(JAVA, 1) == 7
    assert block_end(JAVA, 2) == 5


def test_block_end_of_abstract_declaration():
    assert block_end(["interface X {", "    void go();", "}"], 2) == 2


def test_statement_end():
    assert statement_end(JAVA, 6) == 6
    multi = ["BigDecimal t = a.add(", "               b);"]
    assert statement_end(multi, 1) == 2
