package io.conduit.user;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.function.Consumer;

/**
 * Legacy {@code params.require(:user).permit(:username, :email, :password, :image, :bio)} in
 * UsersController, including Rails' JSON params wrapper (design D1).
 *
 * <ul>
 *   <li>A JSON body without a {@code user} key is wrapped: its top-level keys that are User column
 *       names become {@code user}. {@code password} is not a column, so it is not wrapped.</li>
 *   <li>A missing, null or empty {@code user} is {@code ParameterMissing}: 400.</li>
 *   <li>A {@code user} that is not an object cannot be permitted: legacy raises NoMethodError, 500.</li>
 *   <li>Only the five permitted keys with scalar values are assigned; anything else is ignored.</li>
 * </ul>
 */
public final class UserParams {

    /** Legacy users column names (the params wrapper's attribute list). */
    private static final List<String> COLUMNS =
            List.of("id", "username", "email", "password_digest", "image", "bio", "created_at", "updated_at");

    private final ObjectNode permitted;

    private UserParams(ObjectNode permitted) {
        this.permitted = permitted;
    }

    public static UserParams require(JsonNode body) {
        JsonNode user = body == null || !body.isObject() ? null : body.get("user");
        if (body != null && body.isObject() && !body.has("user")) {
            ObjectNode wrapped = JsonNodeFactory.instance.objectNode();
            for (String column : COLUMNS) {
                if (body.has(column)) {
                    wrapped.set(column, body.get(column));
                }
            }
            user = wrapped;
        }
        if (user == null || user.isNull() || (user.isObject() && user.isEmpty())
                || (user.isTextual() && user.asText().isBlank()) || (user.isArray() && user.isEmpty())) {
            throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "param is missing or the value is empty: user");
        }
        if (!user.isObject()) {
            throw new IllegalArgumentException("undefined method `permit' for " + user.getNodeType());
        }
        ObjectNode permitted = JsonNodeFactory.instance.objectNode();
        for (Iterator<Map.Entry<String, JsonNode>> it = user.fields(); it.hasNext(); ) {
            Map.Entry<String, JsonNode> field = it.next();
            if (PERMITTED.contains(field.getKey()) && (field.getValue().isValueNode())) {
                permitted.set(field.getKey(), field.getValue());
            }
        }
        return new UserParams(permitted);
    }

    private static final List<String> PERMITTED = List.of("username", "email", "password", "image", "bio");

    /** Assigns the permitted attributes in the order they were sent (legacy assign_attributes). */
    public void applyTo(User user) {
        for (Iterator<Map.Entry<String, JsonNode>> it = permitted.fields(); it.hasNext(); ) {
            Map.Entry<String, JsonNode> field = it.next();
            String value = cast(field.getValue());
            setter(user, field.getKey()).accept(value);
        }
    }

    private static Consumer<String> setter(User user, String attribute) {
        return switch (attribute) {
            case "username" -> user::setUsername;
            case "email" -> user::setEmail;
            case "password" -> user::setPassword;
            case "image" -> user::setImage;
            case "bio" -> user::setBio;
            default -> v -> { };
        };
    }

    /** ActiveModel string type cast: null stays nil, true/false become "t"/"f", numbers their text. */
    private static String cast(JsonNode value) {
        if (value.isNull()) {
            return null;
        }
        if (value.isBoolean()) {
            return value.booleanValue() ? "t" : "f";
        }
        return value.asText();
    }
}
