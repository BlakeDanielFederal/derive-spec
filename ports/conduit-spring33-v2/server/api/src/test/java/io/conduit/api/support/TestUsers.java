package io.conduit.api.support;

import io.conduit.core.model.User;
import java.lang.reflect.Field;

/** Builds users with an id, as the database would assign it. */
public final class TestUsers {

  private TestUsers() {}

  public static User user(long id, String username, String email) {
    User user = new User(username, email, "digest");
    try {
      Field field = User.class.getDeclaredField("id");
      field.setAccessible(true);
      field.set(user, id);
    } catch (ReflectiveOperationException e) {
      throw new IllegalStateException(e);
    }
    return user;
  }
}
