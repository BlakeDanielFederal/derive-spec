package io.conduit.api.security;

import static org.springframework.security.web.util.matcher.AntPathRequestMatcher.antMatcher;

import org.springframework.http.HttpMethod;
import org.springframework.security.web.util.matcher.OrRequestMatcher;
import org.springframework.security.web.util.matcher.RequestMatcher;

/**
 * The routes legacy leaves open: no token is needed, and a token sent anyway is not read (legacy
 * skips its token check there entirely). Every other route needs a valid token (RULE-004).
 *
 * <p>Open: login, sign-up, profile show (RULE-037) and the tag list at both its paths (RULE-040).
 */
public final class PublicEndpoints {

  private PublicEndpoints() {}

  public static RequestMatcher matcher() {
    return new OrRequestMatcher(
        antMatcher(HttpMethod.POST, "/api/auth/login"),
        antMatcher(HttpMethod.POST, "/api/users"),
        antMatcher(HttpMethod.GET, "/api/profiles/*"),
        antMatcher(HttpMethod.GET, "/api/tags"),
        antMatcher(HttpMethod.GET, "/tags"));
  }
}
