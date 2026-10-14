from pathlib import Path

from derive_spec.extract import jasper, kettle, plsql, run_all, spring_xml, thymeleaf
from derive_spec.extract import properties as props

F = Path(__file__).parent / "fixtures" / "shop-legacy"


def fx(rel: str) -> tuple[Path, str]:
    return F / rel, rel


def test_spring_xml_beans_from_real_file():
    idx = spring_xml.extract(*fx("src/main/resources/root-context.xml"))
    assert idx is not None
    beans = {s.name: s for s in idx.symbols if s.kind == "bean"}
    assert beans["paymentGateway"].attrs["class"] == "com.acme.shop.service.impl.CardGateway"
    assert idx.symbol("xml:file:src/main/resources/root-context.xml").attrs["component_scan"] == [
        "com.acme.shop.service",
        "com.acme.shop.job",
        "com.acme.shop.scheduler",
        "com.acme.shop.listener",
    ]
    sched = next(s for s in idx.symbols if s.kind == "scheduled")
    assert sched.attrs["cron"] == "0 0 8 * * MON-FRI"
    assert any(e.kind == "scheduled" for e in idx.entrypoints)


def test_spring_xml_security_and_batch():
    sec = spring_xml.extract(*fx("src/main/resources/spring-security.xml"))
    rules = {s.attrs["pattern"]: s for s in sec.symbols if s.kind == "intercept_url"}
    assert rules["/admin/**"].attrs["roles"] == ["ROLE_ADMIN"]
    job = spring_xml.extract(*fx("src/main/resources/job/import-orders.xml"))
    step = next(s for s in job.symbols if s.kind == "step")
    assert step.attrs["refs"]["processor"] == "importOrderProcessor"
    assert any(e.id == "batch_job:importOrdersJob" for e in job.entrypoints)


def test_web_xml():
    idx = spring_xml.extract(*fx("src/main/webapp/WEB-INF/web.xml"))
    web = idx.symbols[0]
    assert web.attrs["servlets"]["spring"]["patterns"] == ["*.do"]
    assert "springSecurityFilterChain" in web.attrs["filters"]


def test_non_spring_xml_ignored(tmp_path):
    (tmp_path / "x.xml").write_text("<root><thing/></root>")
    assert spring_xml.extract(tmp_path / "x.xml", "x.xml") is None


def test_thymeleaf_view():
    idx = thymeleaf.extract(*fx("src/main/webapp/WEB-INF/views/order-details.html"))
    form = idx.symbol("view:order-details#cancelForm")
    assert form is not None
    assert form.attrs["roles"] == ["ROLE_PERMISSION_CANCEL_ORDER"]
    assert form.attrs["conditions"] == ["${order.status == 'Placed'}"]
    qty = idx.symbol("view:order-details#qty")
    assert qty.attrs["validation"]["max"] == "100"
    posts = [e for e in idx.edges if e.kind == "posts_to"]
    assert posts[0].dst == "url:/cancelOrder.do"
    plain = thymeleaf.extract(*fx("src/main/webapp/WEB-INF/web.xml"))
    assert plain is None


def test_plsql_units_and_tables():
    idx = plsql.extract(*fx("src/main/resources/db/procedures/CLOSE_STALE_ORDERS.sql"))
    proc = idx.symbol("sql:procedure:CLOSE_STALE_ORDERS")
    assert (proc.start, proc.end) == (1, 15)
    assert "ORDERS" in proc.attrs["reads"] and "EVENT_HISTORY" in proc.attrs["writes"]
    assert any(e.kind == "db_unit" for e in idx.entrypoints)
    schema = plsql.extract(*fx("src/main/resources/db/schema.sql"))
    orders = schema.symbol("sql:table:ORDERS")
    assert [c["name"] for c in orders.attrs["columns"]][:3] == ["ORDER_ID", "CUSTOMER_ID", "QUANTITY"]


def test_kettle():
    idx = kettle.extract(*fx("src/main/resources/etl/load_partner_orders.ktr"))
    read = idx.symbol("ktr:load_partner_orders/Read partner orders")
    assert read.attrs["reads"] == ["PARTNER_ORDERS"]
    write = idx.symbol("ktr:load_partner_orders/Write orders")
    assert write.attrs["writes"] == ["ORDERS"]
    assert any(e.src == read.id and e.dst == write.id for e in idx.edges)


def test_jasper():
    idx = jasper.extract(*fx("src/main/resources/jr/invoice_report.jrxml"))
    report = idx.symbol("report:invoice_report")
    assert report.attrs["tables_read"] == ["INVOICE"]
    assert [p["name"] for p in report.attrs["parameters"]] == ["orderId"]


def test_run_all_merges_layers():
    idx = run_all(F)
    langs = {f["lang"] for f in idx.files.values()}
    assert {"xml", "properties", "sql", "ktr", "jrxml", "view"} <= langs
    assert idx.symbol("prop:shop.discount.threshold") is not None


def test_properties_continuations_and_comments(tmp_path):
    f = tmp_path / "x.properties"
    f.write_text("# comment\napp.limits=100\\\n  ,200\nsimple plain value\n")
    idx = props.extract(f, "x.properties")
    vals = {s.name: s.attrs["value"] for s in idx.symbols}
    assert vals == {"app.limits": "100,200", "simple": "plain value"}
