from .conftest import FIXTURE  # noqa: F401


def test_checked_in_index_is_linked(fixture_index):
    kinds = {e.kind for e in fixture_index.edges}
    assert {
        "calls",
        "injects",
        "secures",
        "ajax_calls",
        "invokes_procedure",
        "reads_property",
        "renders_view",
        "runs_step",
        "posts_to",
    } <= kinds


def test_xml_wiring_disambiguation(fixture_index):
    pay = fixture_index.symbol(
        "java:method:com.acme.shop.service.impl.OrderServiceImpl.placeOrder:com.acme.shop.domain.Order(java.lang.String,int)"
    )
    gw = [
        e
        for e in fixture_index.edges
        if e.src == pay.id
        and e.kind == "calls"
        and "#" not in e.dst
        and ".charge:" in e.dst.removeprefix("java:method:")
    ]
    conf = sorted(round(e.confidence, 3) for e in gw)
    assert conf == [0.05, 0.95]
    assert any("paymentGateway" in e.reason and e.confidence > 0.9 for e in gw)


def test_security_rule_matches_admin_controller(fixture_index):
    sec = [e for e in fixture_index.edges if e.kind == "secures"]
    admin = [e for e in sec if "AdminController" in e.dst]
    assert admin and any(hasattr_admin(e) for e in admin)
    ep = next(e for e in fixture_index.entrypoints if e.id.startswith("http:AdminController"))
    assert "ROLE_ADMIN" in ep.attrs["roles"]


def hasattr_admin(e):
    return e.src.startswith("xml:intercept-url:")


def test_cross_layer_links(fixture_index):
    proc = [e for e in fixture_index.edges if e.kind == "invokes_procedure"]
    assert proc and proc[0].dst == "sql:procedure:CLOSE_STALE_ORDERS"
    step = [e for e in fixture_index.edges if e.kind == "runs_step"]
    assert step and "ImportOrderProcessor" in step[0].dst
    ajax = [e for e in fixture_index.edges if e.kind == "ajax_calls"]
    assert all(not e.dst.startswith("url:") for e in ajax)
