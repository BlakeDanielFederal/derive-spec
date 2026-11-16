package io.conduit.user;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * The one public representation of a user (legacy {@code User#as_json}, RULE-056, design D5):
 * an allow-list of username, email, image and bio, in the legacy column order. Every response
 * that includes a user is built from here, so no other account attribute (id, password digest,
 * timestamps, the plaintext password) can be exposed.
 */
public final class UserJson {

    private UserJson() {
    }

    /** {@code user.as_json}: the bare attribute map. */
    public static Map<String, Object> of(User user) {
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("username", user.getUsername());
        out.put("email", user.getEmail());
        out.put("image", user.getImage());
        out.put("bio", user.getBio());
        return out;
    }

    /** {@code user.as_json(root: true)}: wrapped as {@code {"user": {...}}}. */
    public static Map<String, Object> rooted(User user) {
        Map<String, Object> out = new LinkedHashMap<>();
        out.put("user", of(user));
        return out;
    }
}
