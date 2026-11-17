package io.conduit.api.security;

import io.conduit.core.model.User;
import java.util.List;
import org.springframework.security.authentication.AbstractAuthenticationToken;
import org.springframework.security.oauth2.jwt.Jwt;

/** An authenticated request: the principal is the token's user, the credentials the token. */
public final class UserAuthentication extends AbstractAuthenticationToken {

  private static final long serialVersionUID = 1L;

  private final transient User user;
  private final transient Jwt jwt;

  public UserAuthentication(User user, Jwt jwt) {
    super(List.of());
    this.user = user;
    this.jwt = jwt;
    setAuthenticated(true);
  }

  @Override
  public User getPrincipal() {
    return user;
  }

  @Override
  public Jwt getCredentials() {
    return jwt;
  }
}
