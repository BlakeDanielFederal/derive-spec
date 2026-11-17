package io.conduit.api.security;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.web.util.matcher.RequestMatcher;

/**
 * Reads the token as the last whitespace-separated word of the Authorization header (RULE-004), so
 * {@code Bearer <jwt>}, {@code Token <jwt>} and a bare {@code <jwt>} all work. No header means no
 * token. On a public endpoint the header is not read at all.
 */
public class LegacyBearerTokenResolver implements BearerTokenResolver {

  private final RequestMatcher publicEndpoints;

  public LegacyBearerTokenResolver(RequestMatcher publicEndpoints) {
    this.publicEndpoints = publicEndpoints;
  }

  @Override
  public String resolve(HttpServletRequest request) {
    if (publicEndpoints.matches(request)) {
      return null;
    }
    String header = request.getHeader(HttpHeaders.AUTHORIZATION);
    if (header == null || header.isBlank()) {
      return null;
    }
    String[] words = header.trim().split("\\s+");
    return words[words.length - 1];
  }
}
