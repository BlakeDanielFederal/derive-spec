package io.conduit.api.security;

import io.conduit.core.model.User;
import java.util.List;
import org.springframework.security.authentication.AbstractAuthenticationToken;
import org.springframework.security.oauth2.jwt.Jwt;

/** An authenticated request: the token's user, loaded for this request, is the principal. */
public final class UserAuthentication extends AbstractAuthenticationToken {

  private static final long serialVersionUID = 1L;

  private final transient User user;
  private final transient Jwt token;

  public UserAuthentication(User user, Jwt token) {
    super(List.of());
    this.user = user;
    this.token = token;
    setAuthenticated(true);
  }

  @Override
  public User getPrincipal() {
    return user;
  }

  @Override
  public Jwt getCredentials() {
    return token;
  }

  @Override
  public String getName() {
    return String.valueOf(user.getId());
  }
}
