package io.conduit.common;

/** A record failed validation and was not saved (legacy: save returned false with errors). */
public class RecordInvalidException extends RuntimeException {

    private final transient ValidationErrors errors;

    public RecordInvalidException(ValidationErrors errors) {
        super("Validation failed: " + errors);
        this.errors = errors;
    }

    public ValidationErrors getErrors() {
        return errors;
    }
}
