package io.conduit.api.response;

import com.fasterxml.jackson.annotation.JsonUnwrapped;
import io.conduit.core.model.User;

/** The login response (RULE-005): the public user fields and the token, at the top level. */
public record LoginResponse(@JsonUnwrapped UserView user, String token) {

  public static LoginResponse of(User user, String token) {
    return new LoginResponse(UserView.of(user), token);
  }
}
