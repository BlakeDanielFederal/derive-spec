package io.conduit.common;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

import java.util.ArrayList;
import java.util.List;
import java.util.Optional;

/**
 * The parts of Rails strong parameters and the JSON params wrapper the legacy controllers use,
 * shared by every {@code *Params} class.
 */
public final class StrongParams {

    private StrongParams() {
    }

    /**
     * {@code params.require(key)} with Rails' JSON params wrapper: a JSON object body without
     * {@code key} is wrapped, its top-level keys that are model column names becoming
     * {@code key}. A missing, null or empty value is {@code ParameterMissing}: 400. A value that
     * is not an object cannot be permitted: legacy raises NoMethodError, 500.
     */
    public static ObjectNode require(JsonNode body, String key, List<String> wrapColumns) {
        JsonNode value = body == null || !body.isObject() ? null : body.get(key);
        if (body != null && body.isObject() && !body.has(key)) {
            ObjectNode wrapped = JsonNodeFactory.instance.objectNode();
            for (String column : wrapColumns) {
                if (body.has(column)) {
                    wrapped.set(column, body.get(column));
                }
            }
            value = wrapped;
        }
        if (value == null || value.isNull() || (value.isObject() && value.isEmpty())
                || (value.isTextual() && value.asText().isBlank()) || (value.isArray() && value.isEmpty())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "param is missing or the value is empty: " + key);
        }
        if (!value.isObject()) {
            throw new LegacyServerError("undefined method `permit' for " + value.getNodeType());
        }
        return (ObjectNode) value;
    }

    /** A permitted scalar (string, number, boolean or null), as {@code permit(:key)} accepts it. */
    public static boolean isScalar(JsonNode value) {
        return value != null && value.isValueNode();
    }

    /**
     * {@code permit(key: [])}: the array, when every element is a permitted scalar, with the
     * nulls removed (ActionDispatch's deep_munge compacts JSON arrays); otherwise absent.
     */
    public static Optional<List<String>> arrayOfScalars(JsonNode value) {
        if (value == null || !value.isArray()) {
            return Optional.empty();
        }
        List<String> out = new ArrayList<>();
        for (JsonNode element : value) {
            if (!element.isValueNode()) {
                return Optional.empty();
            }
            if (!element.isNull()) {
                out.add(cast(element));
            }
        }
        return Optional.of(out);
    }

    /** ActiveModel string type cast: null stays nil, true/false become "t"/"f", numbers their text. */
    public static String cast(JsonNode value) {
        if (value == null || value.isNull()) {
            return null;
        }
        if (value.isBoolean()) {
            return value.booleanValue() ? "t" : "f";
        }
        return value.asText();
    }
}
