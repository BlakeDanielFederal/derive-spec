"""Phase 7: deeper Spring semantics (qualifier/primary/profile DI pruning, events, Activiti delegates,
Spring Data + QueryDSL touches_table) and the flow check (W_FLOW_UNPROVEN)."""

from derive_spec.context import render_text
from derive_spec.index import Index
from derive_spec.verify import verify_document

from .conftest import FIXTURE, doc, evidence, statement

IDX = FIXTURE.parent / "shop-legacy-index" / "index.json"


def _edges(fixture_index, kind):
    return [e for e in fixture_index.edges if e.kind == kind]


def _charge_edge(fixture_index, src_contains, dst_contains):
    for e in fixture_index.edges:
        if (
            e.kind == "calls"
            and any(x in e.src for x in [src_contains])
            and ".charge:" in e.dst
            and dst_contains in e.dst
        ):
            return e
    return None


def test_qualifier_prunes_to_named_bean(fixture_index):
    svc = "java:method:com.acme.shop.service.ReportService.statementCharge"
    card = _charge_edge(fixture_index, svc, "CardGateway")
    bank = _charge_edge(fixture_index, svc, "BankGateway")
    assert card and card.confidence < 0.5, card.reason
    assert bank and bank.confidence > 0.9
    assert "@Qualifier(bankGateway)" in bank.reason
    assert "conditional" in bank.reason  # BankGateway is @Profile("bank")


def test_primary_wins_unqualified_injection(fixture_index):
    svc = "java:method:com.acme.shop.service.RefundService.refundOrder"
    edges = [e for e in fixture_index.edges if e.kind == "calls" and svc in e.src and ".refund:" in e.dst]
    by_impl = {("Card" if "CardGateway" in e.dst else "Bank"): e for e in edges}
    assert by_impl["Card"].confidence > 0.9 and "@Primary" in by_impl["Card"].reason
    assert by_impl["Bank"].confidence < 0.5


def test_xml_wiring_still_wins_by_field_name(fixture_index):
    place = "java:method:com.acme.shop.service.impl.OrderServiceImpl.placeOrder"
    card = _charge_edge(fixture_index, place, "CardGateway")
    bank = _charge_edge(fixture_index, place, "BankGateway")
    assert card.confidence > 0.9 and "wired bean paymentGateway" in card.reason
    assert bank.confidence < 0.5


def test_no_ambiguous_dispatch_remains(fixture_index):
    left = [
        e
        for e in fixture_index.edges
        if e.kind == "calls" and "dispatch to" in e.reason and e.confidence == 0.5
    ]
    assert left == []


def test_publish_event_reaches_listener(fixture_index):
    notifies = _edges(fixture_index, "notifies")
    hit = [
        e
        for e in notifies
        if "OrderServiceImpl.placeOrder" in e.src and "BillingListener.onApplicationEvent" in e.dst
    ]
    assert hit and hit[0].confidence == 0.9
    assert "OrderPlacedEvent" in hit[0].reason


def test_workflow_entrypoint_and_delegate_edges(fixture_index):
    wf = {e.id for e in fixture_index.entrypoints if e.kind == "workflow"}
    # the BPMN process entry plus the JavaDelegate method entry joern_java already emits
    assert {"workflow:orderApproval", "workflow:OrderApprovalDelegate#execute"} <= wf
    delegates = _edges(fixture_index, "delegates")
    assert len(delegates) == 2  # activiti:class and delegateExpression styles
    assert all("OrderApprovalDelegate.execute" in e.dst for e in delegates)
    assert {e.reason.split()[0] for e in delegates} == {"activiti:class", "delegateExpression"}


def test_repository_calls_touch_tables(fixture_index):
    touches = _edges(fixture_index, "touches_table")
    saves = [e for e in touches if "OrderServiceImpl.placeOrder" in e.src and e.dst == "sql:table:ORDERS"]
    assert saves and all("write" in e.reason for e in saves)
    reads = [e for e in touches if "findByStatus" in e.reason and e.dst == "sql:table:ORDERS"]
    assert reads and all("read" in e.reason for e in reads)


def test_querydsl_usage_touches_table(fixture_index):
    touches = [
        e for e in _edges(fixture_index, "touches_table") if "OrderQueryService.shippedOrders" in e.src
    ]
    assert touches and touches[0].dst == "sql:table:ORDERS"
    assert touches[0].reason.startswith("QueryDSL QOrder")


def _qty_statement(**kw):
    extra = {k: kw.pop(k) for k in ("reads", "writes") if k in kw}
    st = statement(
        evidence=[
            evidence(
                "src/main/java/com/acme/shop/service/impl/OrderServiceImpl.java",
                64,
                65,
                "OrderServiceImpl#placeOrder",
                ["if (qty > Limits.MAX_QTY)"],
            )
        ],
        **kw,
    )
    st.update(extra)
    return st


def test_flow_unproven_warns_on_unknown_entity(fixture_index):
    st = _qty_statement(reads=["INVOICES.total"])
    out = verify_document(doc(st), index=fixture_index, source_root=FIXTURE)
    flows = [f for f in out if f.code == "W_FLOW_UNPROVEN"]
    assert len(flows) == 1 and "INVOICES.total" in flows[0].message


def test_flow_check_accepts_known_table(fixture_index):
    st = _qty_statement(writes=["ORDERS.total"])
    out = verify_document(doc(st), index=fixture_index, source_root=FIXTURE)
    assert [f for f in out if f.code == "W_FLOW_UNPROVEN"] == []


def test_flow_check_silent_without_sink_knowledge():
    st = _qty_statement(reads=["MYSTERY.value"])
    empty = Index()  # no edges: the index has no opinion, so no warning
    out = verify_document(doc(st), index=empty, source_root=FIXTURE)
    assert [f for f in out if f.code == "W_FLOW_UNPROVEN"] == []


def test_flow_check_covers_sql_evidence(fixture_index):
    st = statement(
        id="JOB-001",
        title="Close stale orders",
        requirement="The batch job SHALL set STALE orders to EXPIRED per the stored procedure.",
        scenarios=[
            {
                "name": "stale found",
                "when": "a stale order exists",
                "then": "it is marked EXPIRED",
            }
        ],
        evidence=[
            evidence(
                "src/main/resources/db/procedures/CLOSE_STALE_ORDERS.sql",
                1,
                8,
                "procedure:CLOSE_STALE_ORDERS",
                ["CLOSE_STALE_ORDERS"],
            )
        ],
    )
    st["reads"] = ["ORDERS.status"]
    out = verify_document(doc(st), index=Index.load(IDX), source_root=FIXTURE)
    assert [f for f in out if f.code == "W_FLOW_UNPROVEN"] == []


def _class_hierarchy_index(abstract: bool) -> Index:
    """Animal (class) with subclass Dog overriding speak(); Home autowires a field typed Animal."""
    from derive_spec.index import Edge, Symbol

    def t(fqn, simple, inherits, mods):
        return Symbol(
            id=f"java:type:{fqn}",
            file=f"example/{simple}.java",
            lang="java",
            kind="class",
            name=simple,
            start=1,
            end=20,
            names=[simple, fqn],
            attrs={"full_name": fqn, "inherits": inherits, "annotations": [], "modifiers": mods},
        )

    def m(owner, name):
        fid = f"java:method:{owner}.{name}:void()"
        return Symbol(
            id=fid,
            file=f"example/{owner.rsplit('.', 1)[-1]}.java",
            lang="java",
            kind="method",
            name=name,
            start=5,
            end=8,
            names=[name, f"{owner.rsplit('.', 1)[-1]}#{name}"],
            parent=f"java:type:{owner}",
            attrs={"annotations": [], "params": []},
        )

    animal = t("example.Animal", "Animal", [], ["ABSTRACT"] if abstract else [])
    dog = t("example.Dog", "Dog", ["example.Animal"], [])
    home = t("example.Home", "Home", [], [])
    pet = Symbol(
        id="java:field:example.Home.pet",
        file="example/Home.java",
        lang="java",
        kind="field",
        name="pet",
        start=4,
        end=4,
        names=["Home.pet"],
        parent="java:type:example.Home",
        attrs={
            "type": "example.Animal",
            "annotations": [{"name": "Autowired", "args": {}, "code": "@Autowired", "line": 4}],
            "modifiers": [],
            "injected": "Autowired",
        },
    )
    edges = [
        Edge(
            src="java:type:example.Home",
            dst="java:type:example.Animal",
            kind="injects",
            reason="@Autowired field pet",
        ),
    ]
    for target in ("example.Animal", "example.Dog"):
        edges.append(
            Edge(
                src="java:method:example.Home.play:void()",
                dst=f"java:method:{target}.speak:void()",
                kind="calls",
                reason="dispatch to 2 candidates",
                confidence=0.5,
            )
        )
    return Index(
        symbols=[
            animal,
            dog,
            home,
            pet,
            m("example.Animal", "speak"),
            m("example.Dog", "speak"),
            m("example.Home", "play"),
        ],
        edges=edges,
    )


def test_concrete_injected_class_wins_over_subclass_overrides():
    from derive_spec.index.link import link

    idx = link(_class_hierarchy_index(abstract=False))
    by_dst = {e.dst: e for e in idx.edges if e.kind == "calls"}
    animal = by_dst["java:method:example.Animal.speak:void()"]
    dog = by_dst["java:method:example.Dog.speak:void()"]
    assert animal.confidence == 0.95 and animal.reason == "concrete injected type Animal"
    assert dog.confidence == 0.05 and "override candidate" in dog.reason


def test_abstract_declared_type_stays_ambiguous():
    from derive_spec.index.link import link

    idx = link(_class_hierarchy_index(abstract=True))
    confs = {e.dst: e.confidence for e in idx.edges if e.kind == "calls"}
    assert confs == {
        "java:method:example.Animal.speak:void()": 0.5,
        "java:method:example.Dog.speak:void()": 0.5,
    }


def test_bundle_surfaces_touched_tables(fixture_ws, fixture_source_copy):
    from .conftest import build_bundle

    bundle = build_bundle(fixture_ws, fixture_source_copy)
    tables = bundle["linked"]["tables"]
    dsts = {t["dst"] for t in tables}
    assert "sql:table:ORDERS" in dsts
    text = render_text(bundle)
    assert "tables:" in text and "ORDERS" in text
