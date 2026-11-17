package io.conduit.api.security;

import jakarta.servlet.http.HttpServletRequest;
import java.util.Locale;
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.server.resource.InvalidBearerTokenException;
import org.springframework.security.oauth2.server.resource.web.BearerTokenResolver;
import org.springframework.security.web.util.matcher.RequestMatcher;

/**
 * Reads the token from the Authorization header in the forms legacy clients send: {@code Bearer
 * <jwt>}, {@code Token <jwt>} or the bare token. Requests that skip authentication (the public
 * endpoints and requests no controller handles) are not read at all, so a stale or broken token
 * there is ignored as legacy ignores it.
 */
public class LegacyBearerTokenResolver implements BearerTokenResolver {

  private final RequestMatcher skipAuthentication;

  public LegacyBearerTokenResolver(RequestMatcher skipAuthentication) {
    this.skipAuthentication = skipAuthentication;
  }

  @Override
  public String resolve(HttpServletRequest request) {
    String header = request.getHeader(HttpHeaders.AUTHORIZATION);
    if (header == null || skipAuthentication.matches(request)) {
      return null;
    }
    String[] parts = header.trim().split("\\s+");
    String token = parts[parts.length - 1];
    if (parts.length > 2 || token.isEmpty() || isScheme(token) && parts.length == 1) {
      throw new InvalidBearerTokenException("malformed Authorization header");
    }
    if (parts.length == 2 && !isScheme(parts[0])) {
      throw new InvalidBearerTokenException("unsupported Authorization scheme");
    }
    return token;
  }

  private static boolean isScheme(String value) {
    String scheme = value.toLowerCase(Locale.ROOT);
    return scheme.equals("bearer") || scheme.equals("token");
  }
}
