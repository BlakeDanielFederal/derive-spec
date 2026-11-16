package io.conduit.auth;

import com.fasterxml.jackson.databind.JsonNode;
import io.conduit.user.PasswordDigester;
import io.conduit.user.User;
import io.conduit.user.UserJson;
import io.conduit.user.UserRepository;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Optional;

/**
 * Legacy AuthenticationController#login (RULE-006): POST /api/auth/login with top-level
 * {@code email} and {@code password}. Success is 200 with the user's public fields plus
 * {@code token} (not nested under "user"); an unknown email and a wrong password take the same
 * path and both give 401 {@code {"error":"Unauthorized"}}.
 */
@RestController
@SkipAuthorization
public class AuthenticationController {

    private final UserRepository users;
    private final PasswordDigester digester;
    private final JsonWebToken jwt;

    public AuthenticationController(UserRepository users, PasswordDigester digester, JsonWebToken jwt) {
        this.users = users;
        this.digester = digester;
        this.jwt = jwt;
    }

    @PostMapping("/api/auth/login")
    public ResponseEntity<Object> login(@RequestBody(required = false) JsonNode body, HttpServletRequest request) {
        String email = param(body, request, "email");
        String password = param(body, request, "password");
        // User.find_by_email(params[:email]); @user&.authenticate(params[:password])
        Optional<User> user = email == null ? Optional.empty() : users.findByEmail(email);
        if (user.isPresent() && digester.matches(password, user.get().getPasswordDigest())) {
            Map<String, Object> payload = new LinkedHashMap<>();
            payload.put("user_id", user.get().getId());
            Map<String, Object> out = UserJson.of(user.get());
            out.put("token", jwt.encode(payload));
            return ResponseEntity.ok(out);
        }
        return ResponseEntity.status(HttpStatus.UNAUTHORIZED)
                .body(AuthorizationInterceptor.Unauthorized.body("error"));
    }

    /** Legacy params: the JSON body's top-level value, else the query/form parameter. */
    private static String param(JsonNode body, HttpServletRequest request, String name) {
        if (body != null && body.isObject() && body.has(name)) {
            JsonNode value = body.get(name);
            return value.isNull() || value.isContainerNode() ? null : value.asText();
        }
        return request.getParameter(name);
    }
}
