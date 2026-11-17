package io.conduit.core.model;

import java.util.Objects;

/** A record that belongs to one user through its {@code user_id} (articles, comments). */
public interface Owned {

  /** The {@code user_id} of the record. */
  Long ownerId();

  /**
   * The single ownership check (RULE-012): true only when the record's user id equals the given
   * user's id.
   */
  default boolean isOwnedBy(User user) {
    return user != null && ownerId() != null && Objects.equals(ownerId(), user.getId());
  }
}
