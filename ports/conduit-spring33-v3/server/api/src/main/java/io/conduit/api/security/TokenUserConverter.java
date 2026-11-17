package io.conduit.api.security;

import io.conduit.core.service.UserService;
import org.springframework.core.convert.converter.Converter;
import org.springframework.security.authentication.AbstractAuthenticationToken;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.InvalidBearerTokenException;

/**
 * Turns a verified token into the current user, loading the user on every request so a deleted
 * user's token stops working at once (RULE-004). A missing, non-numeric or unknown {@code user_id}
 * fails authentication (401).
 */
public class TokenUserConverter implements Converter<Jwt, AbstractAuthenticationToken> {

  private final UserService users;

  public TokenUserConverter(UserService users) {
    this.users = users;
  }

  @Override
  public AbstractAuthenticationToken convert(Jwt jwt) {
    Object claim = jwt.getClaims().get(TokenService.USER_ID);
    if (!(claim instanceof Long id)) {
      throw new InvalidBearerTokenException("The token names no user");
    }
    return users
        .findById(id)
        .map(user -> new UserAuthentication(user, jwt))
        .orElseThrow(() -> new InvalidBearerTokenException("The token's user does not exist"));
  }
}
