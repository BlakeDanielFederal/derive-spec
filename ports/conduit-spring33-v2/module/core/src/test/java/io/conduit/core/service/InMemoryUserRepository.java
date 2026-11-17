package io.conduit.core.service;

import io.conduit.core.model.User;
import io.conduit.core.repository.UserRepository;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;
import java.util.Optional;

/** In-memory fake of the user repository port for core unit tests. */
class InMemoryUserRepository implements UserRepository {

  final List<User> saved = new ArrayList<>();
  private long lastId;

  /** Plays the database's identity column: the entity has no id setter on purpose. */
  private static void assignId(User user, long id) {
    try {
      java.lang.reflect.Field field = User.class.getDeclaredField("id");
      field.setAccessible(true);
      field.set(user, id);
    } catch (ReflectiveOperationException e) {
      throw new IllegalStateException(e);
    }
  }

  @Override
  public User save(User user) {
    if (user.getId() == null) {
      assignId(user, ++lastId);
    }
    if (!saved.contains(user)) {
      saved.add(user);
    }
    return user;
  }

  @Override
  public Optional<User> findById(Long id) {
    return saved.stream().filter(u -> Objects.equals(u.getId(), id)).findFirst();
  }

  @Override
  public Optional<User> findByEmail(String email) {
    return saved.stream().filter(u -> Objects.equals(u.getEmail(), email)).findFirst();
  }

  @Override
  public Optional<User> findByUsername(String username) {
    return saved.stream().filter(u -> Objects.equals(u.getUsername(), username)).findFirst();
  }

  @Override
  public boolean existsByUsername(String username) {
    return findByUsername(username).isPresent();
  }

  @Override
  public boolean existsByEmail(String email) {
    return findByEmail(email).isPresent();
  }

  @Override
  public void delete(User user) {
    saved.remove(user);
  }
}
