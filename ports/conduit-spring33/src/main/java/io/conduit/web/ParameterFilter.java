package io.conduit.web;

import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;

/**
 * ActiveSupport::ParameterFilter as configured by legacy {@code filter_parameter_logging.rb}
 * (RULE-064): a parameter whose name contains one of the fragments (case-insensitive substring)
 * has its value replaced by {@code [FILTERED]}, at any depth of nested hashes and arrays.
 */
public final class ParameterFilter {

    public static final String FILTERED = "[FILTERED]";

    /** Legacy {@code Rails.application.config.filter_parameters += [...]}. */
    public static final List<String> LEGACY_FRAGMENTS =
            List.of("passw", "secret", "token", "_key", "crypt", "salt", "certificate", "otp", "ssn");

    private final List<String> fragments;

    private ParameterFilter(List<String> fragments) {
        this.fragments = fragments.stream().map(f -> f.toLowerCase(Locale.ROOT)).toList();
    }

    /** The filters configured elsewhere, with the legacy fragments appended (never replacing them). */
    public static ParameterFilter withLegacyFragments(List<String> configured) {
        List<String> all = new ArrayList<>(configured == null ? List.of() : configured);
        all.addAll(LEGACY_FRAGMENTS);
        return new ParameterFilter(all);
    }

    public List<String> fragments() {
        return fragments;
    }

    public boolean sensitive(String name) {
        String lower = name.toLowerCase(Locale.ROOT);
        return fragments.stream().anyMatch(lower::contains);
    }

    public Map<String, Object> filter(Map<String, ?> params) {
        Map<String, Object> out = new LinkedHashMap<>();
        params.forEach((k, v) -> out.put(k, sensitive(k) ? FILTERED : filterValue(v)));
        return out;
    }

    @SuppressWarnings("unchecked")
    private Object filterValue(Object value) {
        if (value instanceof Map<?, ?> map) {
            return filter((Map<String, ?>) map);
        }
        if (value instanceof List<?> list) {
            return list.stream().map(this::filterValue).toList();
        }
        return value;
    }
}
