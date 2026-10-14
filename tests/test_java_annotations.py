from derive_spec.index.java_annotations import http_methods, mapping_paths, parse, property_key, roles


def test_parse_request_mapping():
    name, args = parse('@RequestMapping(value = "/orderDetails.do", method = RequestMethod.GET)')
    assert name == "RequestMapping"
    assert mapping_paths(args) == ["/orderDetails.do"]
    assert http_methods(name, args) == ["GET"]


def test_parse_arrays_and_multiple_mapping_attrs():
    name, args = parse(
        '@RequestMapping(value={"/a.do", "/b.do"}, method={RequestMethod.POST, RequestMethod.GET})'
    )
    assert mapping_paths(args) == ["/a.do", "/b.do"]
    assert http_methods(name, args) == ["GET", "POST"]


def test_mapping_shorthands():
    name, args = parse('@PostMapping("/x.do")')
    assert http_methods(name, args) == ["POST"]
    assert mapping_paths(args) == ["/x.do"]


def test_roles_from_spel():
    assert roles("@PreAuthorize(\"hasRole('ROLE_PERMISSION_VIEW_ORDER')\")") == ["ROLE_PERMISSION_VIEW_ORDER"]
    expr = "hasAnyRole('A','B') or hasRole('C')"
    assert roles(expr) == ["A", "B", "C"]
    assert roles("isAuthenticated()") == []


def test_quoted_expression_in_annotation_code():
    _, args = parse("@PreAuthorize(\"hasRole('ROLE_PERMISSION_PLACE_ORDER')\")")
    assert roles(args["value"][0]) == ["ROLE_PERMISSION_PLACE_ORDER"]


def test_property_key():
    assert property_key("${shop.discount.threshold}") == "shop.discount.threshold"
    assert property_key("${feature.enabled:false}") == "feature.enabled"
    assert property_key("plain") is None


def test_scheduled_cron():
    _, args = parse('@Scheduled(cron = "0 0 2 * * *")')
    assert args["cron"] == ["0 0 2 * * *"]
