package io.conduit.auth;

import com.fasterxml.jackson.databind.ObjectMapper;
import io.conduit.user.User;
import io.conduit.user.UserRepository;
import jakarta.servlet.DispatcherType;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.method.HandlerMethod;
import org.springframework.web.servlet.HandlerInterceptor;

import java.io.IOException;
import java.util.Map;
import java.util.Optional;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Legacy {@code ApplicationController#authorize_request} (RULE-046), run before every controller
 * action that is not marked {@link SkipAuthorization} (RULE-054).
 *
 * <ul>
 *   <li>The token is the last whitespace-separated word of the Authorization header, whatever the
 *       scheme ({@code "Token x"}, {@code "Bearer x"}, a bare {@code "x"}, ...); no header means a
 *       nil token.</li>
 *   <li>Any decode failure and a token whose {@code user_id} names no user give
 *       401 {@code {"errors":"Unauthorized"}}. The user is looked up on every request, so a
 *       deleted user's token stops working at once.</li>
 * </ul>
 *
 * <p>It runs as a handler interceptor, after routing and before argument binding, like a Rails
 * before_action: unknown routes still answer 404, and a request body is not parsed before the
 * token has been checked.
 */
@Component
public class AuthorizationInterceptor implements HandlerInterceptor {

    /** Request attribute holding the authenticated {@link User} (legacy {@code @current_user}). */
    public static final String CURRENT_USER = AuthorizationInterceptor.class.getName() + ".currentUser";
    /** Request attribute holding the decoded token claims (legacy {@code @decoded}). */
    public static final String DECODED = AuthorizationInterceptor.class.getName() + ".decoded";

    private static final Pattern LEADING_INT = Pattern.compile("^\\s*([+-]?\\d+)");

    private final JsonWebToken jwt;
    private final UserRepository users;
    private final ObjectMapper json;

    public AuthorizationInterceptor(JsonWebToken jwt, UserRepository users, ObjectMapper json) {
        this.jwt = jwt;
        this.users = users;
        this.json = json;
    }

    @Override
    public boolean preHandle(HttpServletRequest request, HttpServletResponse response, Object handler)
            throws IOException {
        // Only the client's own request is authorized; the container's error dispatch (/error,
        // rendering a 400/404/500 raised after authorization or by routing) is not.
        if (request.getDispatcherType() != DispatcherType.REQUEST
                || !(handler instanceof HandlerMethod method) || skipsAuthorization(method)) {
            return true;
        }
        try {
            Map<String, Object> decoded = jwt.decode(tokenFrom(request.getHeader(HttpHeaders.AUTHORIZATION)));
            Optional<User> user = userId(decoded.get("user_id")).flatMap(users::findById);
            if (user.isEmpty()) {
                // ActiveRecord::RecordNotFound
                return renderUnauthorized(response);
            }
            request.setAttribute(DECODED, decoded);
            request.setAttribute(CURRENT_USER, user.get());
            return true;
        } catch (JwtDecodeException e) {
            return renderUnauthorized(response);
        }
    }

    static boolean skipsAuthorization(HandlerMethod method) {
        return method.hasMethodAnnotation(SkipAuthorization.class)
                || method.getBeanType().isAnnotationPresent(SkipAuthorization.class);
    }

    /** {@code header.split(' ').last if header}: Ruby's awk-style split on whitespace runs. */
    static String tokenFrom(String header) {
        if (header == null) {
            return null;
        }
        String[] words = header.trim().split("\\s+");
        String last = words[words.length - 1];
        return last.isEmpty() ? null : last;
    }

    /** {@code User.find(@decoded[:user_id])}: the id cast like an ActiveRecord integer attribute. */
    static Optional<Long> userId(Object claim) {
        if (claim instanceof Number n) {
            return Optional.of(n.longValue());
        }
        if (claim instanceof String s) {
            Matcher m = LEADING_INT.matcher(s);
            if (m.find()) {
                try {
                    return Optional.of(Long.parseLong(m.group(1)));
                } catch (NumberFormatException overflow) {
                    return Optional.empty();
                }
            }
        }
        return Optional.empty();
    }

    private boolean renderUnauthorized(HttpServletResponse response) throws IOException {
        Unauthorized.render(response, json, "errors");
        return false;
    }

    /** The two legacy 401 bodies: {@code {"errors":"Unauthorized"}} and login's {@code {"error":...}}. */
    public static final class Unauthorized {

        private Unauthorized() {
        }

        public static Map<String, String> body(String key) {
            return Map.of(key, "Unauthorized");
        }

        static void render(HttpServletResponse response, ObjectMapper json, String key) throws IOException {
            response.setStatus(HttpServletResponse.SC_UNAUTHORIZED);
            response.setContentType(MediaType.APPLICATION_JSON_VALUE);
            response.setCharacterEncoding("UTF-8");
            json.writeValue(response.getOutputStream(), body(key));
        }
    }
}
