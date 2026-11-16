package io.conduit.common;

import jakarta.validation.ConstraintViolation;
import jakarta.validation.Validator;
import org.springframework.stereotype.Component;

import java.util.Comparator;
import java.util.Set;

/**
 * Runs the Bean Validation constraints of an entity property by property, in the order given,
 * so that errors are reported in the legacy model's declaration order.
 */
@Component
public class RecordValidator {

    private final Validator validator;

    public RecordValidator(Validator validator) {
        this.validator = validator;
    }

    public void validateProperties(ValidationErrors errors, Object record, String... properties) {
        for (String property : properties) {
            Set<ConstraintViolation<Object>> violations = validator.validateProperty(record, property);
            violations.stream()
                    .sorted(Comparator.comparing(ConstraintViolation::getMessage))
                    .forEach(v -> errors.add(toAttribute(property), v.getMessage()));
        }
    }

    /** Java property names are reported under the legacy snake_case attribute names. */
    static String toAttribute(String property) {
        return property.replaceAll("([a-z])([A-Z])", "$1_$2").toLowerCase();
    }
}
