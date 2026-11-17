package io.conduit.api.security;

import io.conduit.core.model.User;
import io.conduit.core.service.UserService;
import org.springframework.core.convert.converter.Converter;
import org.springframework.security.authentication.AbstractAuthenticationToken;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.security.oauth2.server.resource.InvalidBearerTokenException;
import org.springframework.stereotype.Component;

/**
 * Turns a verified token into the current user (RULE-042). A token without a numeric {@code
 * user_id}, or whose user no longer exists, is an invalid token and ends in the legacy 401.
 */
@Component
public class UserJwtAuthenticationConverter implements Converter<Jwt, AbstractAuthenticationToken> {

  private final UserService users;

  public UserJwtAuthenticationConverter(UserService users) {
    this.users = users;
  }

  @Override
  public AbstractAuthenticationToken convert(Jwt jwt) {
    if (!(jwt.getClaims().get(TokenService.USER_ID) instanceof Number id)) {
      throw new InvalidBearerTokenException("token has no user id");
    }
    User user =
        users
            .findById(id.longValue())
            .orElseThrow(() -> new InvalidBearerTokenException("token user does not exist"));
    return new UserAuthentication(user, jwt);
  }
}
