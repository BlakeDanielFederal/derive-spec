package io.conduit.user;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.JsonNodeFactory;
import com.fasterxml.jackson.databind.node.ObjectNode;
import io.conduit.common.StrongParams;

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
        ObjectNode user = StrongParams.require(body, "user", COLUMNS);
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

    private static String cast(JsonNode value) {
        return StrongParams.cast(value);
    }
}
