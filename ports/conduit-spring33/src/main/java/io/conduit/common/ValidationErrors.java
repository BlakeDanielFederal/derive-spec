package io.conduit.common;

import java.util.ArrayList;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Per-attribute validation errors in insertion order, mirroring ActiveModel::Errors#to_hash:
 * attributes appear in the order their first error was added, and a repeated message for the
 * same attribute is reported once.
 */
public final class ValidationErrors {

    public static final String BLANK = "can't be blank";
    public static final String TAKEN = "has already been taken";
    public static final String MUST_EXIST = "must exist";

    private final Map<String, List<String>> messages = new LinkedHashMap<>();

    public void add(String attribute, String message) {
        List<String> list = messages.computeIfAbsent(attribute, k -> new ArrayList<>());
        if (!list.contains(message)) {
            list.add(message);
        }
    }

    public boolean isEmpty() {
        return messages.isEmpty();
    }

    public List<String> on(String attribute) {
        return messages.getOrDefault(attribute, List.of());
    }

    public Map<String, List<String>> asMap() {
        Map<String, List<String>> copy = new LinkedHashMap<>();
        messages.forEach((k, v) -> copy.put(k, List.copyOf(v)));
        return Collections.unmodifiableMap(copy);
    }

    @Override
    public String toString() {
        return messages.toString();
    }
}
