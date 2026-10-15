"""Verifier checks against the checked-in fixture index (no Joern needed)."""

from derive_spec.verify import verify_document

from .conftest import doc, evidence, statement

SERVICE = "src/main/java/com/acme/shop/service/impl/OrderServiceImpl.java"
SECURITY = "src/main/resources/spring-security.xml"
VIEW = "src/main/webapp/WEB-INF/views/order-details.html"
PROC = "src/main/resources/db/procedures/CLOSE_STALE_ORDERS.sql"


def run(d, idx, root, archmap=None):
    return verify_document(d, index=idx, source_root=root, archmap=archmap)


def codes(findings):
    return {(f.level, f.code) for f in findings}


class TestPositive:
    def test_java_statement_passes(self, fixture_index, source_root, fixture_map):
        st = statement(
            evidence=[evidence(SERVICE, 64, 65, "OrderServiceImpl#placeOrder", ["if (qty > Limits.MAX_QTY)"])]
        )
        findings = run(doc(st), fixture_index, source_root, fixture_map)
        assert findings == []

    def test_shorthand_symbol_name(self, fixture_index, source_root):
        st = statement(evidence=[evidence(SERVICE, 64, 65, "placeOrder", ["if (qty > Limits.MAX_QTY)"])])
        assert run(doc(st), fixture_index, source_root) == []

    def test_java_constant_grounds_literal(self, fixture_index, source_root):
        """100 comes through Limits.MAX_QTY, which the cited if-else references."""
        ev = [evidence(SERVICE, 64, 65, "placeOrder", ["Limits.MAX_QTY"])]
        st = statement(
            requirement='The system SHALL reject an order with quantity above 100, with the message "too many".',
            evidence=ev,
        )
        assert run(doc(st), fixture_index, source_root) == []

    def test_security_xml_evidence(self, fixture_index, source_root, fixture_map):
        st = statement(
            module="order",
            fp="cancel-order",
            kind="authorization",
            title="Admin area restricted",
            requirement="The system SHALL let only administrators use the administration area.",
            scenarios=[
                {
                    "name": "Admin area",
                    "when": "a user opens a page of the administration area",
                    "then": "access is granted only if the user is an administrator",
                }
            ],
            evidence=[evidence(SECURITY, 10, 10, "intercept-url:/admin/**", ["hasRole('ROLE_ADMIN')"])],
        )
        assert run(doc(st), fixture_index, source_root, fixture_map) == []
        # the role constant belongs in the evidence: written into the requirement it warns, never errors
        raw = {**st, "requirement": 'The system SHALL require role "ROLE_ADMIN" for the administration area.'}
        found = run(doc(raw), fixture_index, source_root, fixture_map)
        assert [f.code for f in found] == ["W_IMPL_DETAIL"]

    def test_view_evidence(self, fixture_index, source_root, fixture_map):
        st = statement(
            kind="validation",
            title="Client-side quantity cap",
            requirement="The order quantity field SHALL accept at most 100 items in the browser.",
            scenarios=[
                {
                    "name": "Max items",
                    "when": "a quantity above 100 is typed",
                    "then": "the input rejects the value",
                }
            ],
            evidence=[evidence(VIEW, 20, 20, "view:order-details#qty", ['max="100"'])],
        )
        assert run(doc(st), fixture_index, source_root, fixture_map) == []

    def test_procedure_evidence(self, fixture_index, source_root, fixture_map):
        st = statement(
            module="order",
            fp="expire-order",
            kind="state_transition",
            title="Stale orders expire",
            requirement='A nightly job SHALL set Pending orders older than 30 minutes to "Expired".',
            scenarios=[
                {
                    "name": "Pending too long",
                    "when": 'an order stays "Pending" for 30 minutes',
                    "then": 'its status becomes "Expired"',
                }
            ],
            evidence=[evidence(PROC, 10, 13, "procedure:CLOSE_STALE_ORDERS", ["UPDATE ORDERS"])],
        )
        assert run(doc(st), fixture_index, source_root, fixture_map) == []


class TestNegatives:
    def test_schema_error(self, fixture_index, source_root):
        findings = run({"packages": []}, fixture_index, source_root)
        assert ("ERROR", "E_SCHEMA") in codes(findings)

    def test_file_missing(self, fixture_index, source_root):
        st = statement(evidence=[evidence("src/Nope.java", 1, 2, "x", ["y"])])
        assert ("ERROR", "E_FILE_MISSING") in codes(run(doc(st), fixture_index, source_root))

    def test_range_outside_file(self, fixture_index, source_root):
        st = statement(evidence=[evidence(SERVICE, 900, 901, "placeOrder", ["x"])])
        assert ("ERROR", "E_RANGE") in codes(run(doc(st), fixture_index, source_root))

    def test_anchor_not_in_range(self, fixture_index, source_root):
        st = statement(evidence=[evidence(SERVICE, 64, 65, "placeOrder", ["if (qty > 999)"])])
        assert ("ERROR", "E_ANCHOR_NOT_FOUND") in codes(run(doc(st), fixture_index, source_root))

    def test_anchor_crosses_range_boundary(self, fixture_index, source_root):
        ev = evidence(
            SERVICE,
            64,
            66,
            "placeOrder",
            ['if (qty > Limits.MAX_QTY) {\n    throw new IllegalArgumentException("too many");\n}'],
        )
        assert (
            run(
                doc(
                    statement(evidence=[ev]),
                ),
                fixture_index,
                source_root,
            )
            == []
        )  # fully inside → OK
        st2 = statement(
            evidence=[
                evidence(
                    SERVICE,
                    64,
                    65,
                    "placeOrder",
                    ['throw new IllegalArgumentException("too many");\n    save()'],
                )
            ]
        )
        assert ("ERROR", "E_ANCHOR_NOT_FOUND") in codes(run(doc(st2), fixture_index, source_root))

    def test_symbol_wrong_method(self, fixture_index, source_root):
        st = statement(evidence=[evidence(SERVICE, 64, 65, "expireStaleOrders", ["Limits.MAX_QTY"])])
        findings = run(doc(st), fixture_index, source_root)
        assert ("ERROR", "E_SYMBOL_MISMATCH") in codes(findings)

    def test_symbol_unknown(self, fixture_index, source_root):
        st = statement(evidence=[evidence(SERVICE, 64, 65, "doesNotExist", ["x"])])
        assert ("ERROR", "E_SYMBOL_MISMATCH") in codes(run(doc(st), fixture_index, source_root))

    def test_symbol_sql_case_insensitive(self, fixture_index, source_root):
        st = statement(
            fp="expire-order",
            kind="state_transition",
            requirement='The procedure SHALL update ORDERS rows to "Expired".',
            scenarios=[{"name": "n", "when": "w", "then": 'status is set to "Expired"'}],
            evidence=[evidence(PROC, 10, 13, "procedure:close_stale_orders", ["UPDATE ORDERS"])],
        )
        assert run(doc(st), fixture_index, source_root) == []

    def test_ungrounded_string(self, fixture_index, source_root):
        st = statement(
            requirement='The system SHALL reply with "way too many items in the basket".',
            evidence=[evidence(SERVICE, 64, 65, "placeOrder", ["if (qty > Limits.MAX_QTY)"])],
        )
        assert ("ERROR", "E_LITERAL_UNGROUNDED") in codes(run(doc(st), fixture_index, source_root))

    def test_ungrounded_number(self, fixture_index, source_root):
        st = statement(
            requirement="The system SHALL allow a discount of 25 percent.",
            scenarios=[{"name": "n", "when": "w", "then": "t 25"}],
            evidence=[evidence(SERVICE, 68, 69, "placeOrder", ["0.90"])],
        )
        assert ("ERROR", "E_LITERAL_UNGROUNDED") in codes(run(doc(st), fixture_index, source_root))

    def test_placement_unknown_feature_package(self, fixture_index, source_root, fixture_map):
        st = statement(
            module="order", fp="teleport-order", evidence=[evidence(SERVICE, 64, 65, "placeOrder", ["x"])]
        )
        d = doc(st)
        findings = run(d, fixture_index, source_root, fixture_map)
        assert ("ERROR", "E_PLACEMENT") in codes(findings)

    def test_dup_id_and_title(self, fixture_index, source_root):
        ev = evidence(SERVICE, 64, 65, "placeOrder", ["if (qty > Limits.MAX_QTY)"])
        a = statement(id="ORD-001", evidence=[ev])
        b = statement(id="ORD-001", evidence=[ev])
        findings = run(doc(a, b), fixture_index, source_root)
        assert ("ERROR", "E_DUP_ID") in codes(findings)
        assert ("ERROR", "E_DUP_TITLE") in codes(findings)

    def test_no_shall(self, fixture_index, source_root):
        st = statement(
            requirement='The system should reject orders above 100 with "too many".',
            evidence=[evidence(SERVICE, 64, 65, "placeOrder", ["if (qty > Limits.MAX_QTY)"])],
        )
        assert ("ERROR", "E_NO_SHALL") in codes(run(doc(st), fixture_index, source_root))

    def test_purpose_tbd(self, fixture_index, source_root):
        st = statement(evidence=[evidence(SERVICE, 64, 65, "placeOrder", ["if (qty > Limits.MAX_QTY)"])])
        findings = run(
            doc(st, purpose="TBD - to be written once the domain review happens, please."),
            fixture_index,
            source_root,
        )
        assert ("ERROR", "E_PURPOSE_LEN") in codes(findings)

    def test_scenario_shape_warning(self, fixture_index, source_root):
        st = statement(
            scenarios=[
                {
                    "name": "n",
                    "when": "the customer orders 100 items",
                    "then": 'when rejected the message is "too many"',
                }
            ],
            evidence=[evidence(SERVICE, 64, 65, "placeOrder", ["if (qty > Limits.MAX_QTY)"])],
        )
        findings = run(doc(st), fixture_index, source_root)
        assert codes(findings) == {("WARN", "W_SCENARIO_SHAPE")}
